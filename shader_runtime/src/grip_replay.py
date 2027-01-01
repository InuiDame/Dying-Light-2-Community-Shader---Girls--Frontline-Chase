"""Offline wrist-local FK comparison. No mesh, weapon or game writes."""
import json
from pathlib import Path
import numpy as np
from .weapon_grip_channel_report import glb_doc, accessor_values, angle

ROOT=Path(__file__).parents[2]
REPORT=ROOT/'shader_runtime/report'
EXPORT=ROOT/'work/animation_exports'

def load(p): return json.loads(p.read_text(encoding='utf-8'))

def rot(q):
    q=np.asarray(q,float)
    norm=np.linalg.norm(q,axis=-1,keepdims=True)
    if not np.all(np.isfinite(norm)) or np.any(norm<1e-8): raise ValueError('bad quaternion')
    x,y,z,w=(q/norm).T
    return np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],axis=-1).reshape(q.shape[:-1]+(3,3))

def basis(a,b):
    x=a/np.linalg.norm(a); z=np.cross(x,b); z/=np.linalg.norm(z)
    return np.column_stack([x,np.cross(z,x),z])

def replay(p,bones,unit,plan):
    doc,blob=glb_doc(p); anim,=doc['animations']; nodes=doc['nodes']
    rest={n['name']:n for n in nodes if 'name' in n}
    tracks={}; times=None
    for c in anim['channels']:
        t=c['target']; name=nodes[t['node']]['name']; prop=t['path']
        if 'finger' not in name and 'hand' not in name: continue
        s=anim['samplers'][c['sampler']]; ts=np.array(accessor_values(doc,blob,s['input'])).ravel()
        v=np.array(accessor_values(doc,blob,s['output']))
        if times is None: times=ts
        if not np.array_equal(times,ts) or len(v)!=len(ts) or not np.isfinite(v).all() or not np.all(np.diff(ts)>0): raise ValueError(name)
        tracks[name,prop]=v
    result={'clip':p.stem,'samples':len(times),'hands':{}}
    for side,jp in [('l_','左'),('r_','右')]:
        h=side+'handholder'; v=tracks[h,'translation']; prefix=side+'finger'
        def pos(n): return np.array(bones[jp+n]['pos'])*unit
        def offset(n): return pos(n)-pos('手首')
        def trans(n): return np.array(rest[prefix+n]['translation'])
        align=basis(trans('20'),trans('10')-trans('40')) @ basis(offset('中指１'),offset('人指１')-offset('小指１')).T
        def amplitude(n):
            q=tracks[n,'rotation']; return round(max(angle(q[0],x) for x in q),3)
        hand={'holder_shift_from_start_mm':round(float(np.linalg.norm(v-v[0],axis=1).max()*1000),3),'holder_rotation_deg':amplitude(h),'wrist_rotation_deg':amplitude(side+'hand'),'rotation_from_first_deg':{},'chains':{}}
        result['hands'][side[0]]=hand
        for i,(label,j) in enumerate(zip(['thumb','index','middle','ring','little'],'親人中薬小')):
            chain=[j+'指'+x for x in ('０１２' if not i else '１２３')]
            parent='手首'
            for n in chain:
                if bones[jp+n]['parent']!=bones[jp+parent]['index']: raise ValueError(n)
                parent=n
            pts=[align@offset(n) for n in chain]; pts.append(pts[-1]+align@np.array(bones[jp+chain[-1]]['tail'])*unit)
            ids=[prefix+str(i)+str(k) for k in range(int(not i),4)]
            expected=[side+x for x in plan['finger_chains'][label]['dl2']]
            if expected!=ids[:3]: raise ValueError(expected)
            bind=np.eye(3); pose=np.eye(3); deltas=[]; prev=side+'hand'
            for n in ids:
                if not any(nodes[k]['name']==n for k in rest[prev]['children']): raise ValueError(n)
                bind=bind@rot(rest[n]['rotation']); pose=pose@rot(tracks[n,'rotation']); deltas.append(pose@bind.T)
                hand['rotation_from_first_deg'][n]=amplitude(n); prev=n
            # Compare 10/11/12 against folding the metacarpal into 11, then 12/13.
            for mode,ds in [('current',deltas[:3]),('combined',deltas[-3:])]:
                tip=pts[0].copy(); error=0.
                for d,seg in zip(ds,np.diff(pts,axis=0)):
                    moved=d@seg; tip=tip+moved
                    error=max(error,float(abs(np.linalg.norm(moved,axis=1)-np.linalg.norm(seg)).max()))
                travel=np.linalg.norm(tip-tip[0],axis=1)*1000
                hand['chains'].setdefault(mode,{})[label]={'max_tip_motion_mm':round(float(travel.max()),3),'peak_sample':int(travel.argmax()),'max_length_error_m':error}
    return result

def main():
    plan=load(REPORT/'model_first_retarget_mishty.json'); cal=load(REPORT/'model_first_calibration_mishty.json')
    bones={b['name']:b for b in load(ROOT/'work/dl2_assets/mmd_bones.json')}
    clips=[]
    # Weapon/reload clips are the authoritative grip layer. The player_fpp and
    # player_tpp folders provide locomotion/action controls for cross-view
    # validation; none of them are written back to Anim2 in this stage.
    for folder in ('weapon','reload','player_fpp','player_tpp'):
        for row in load(EXPORT/folder/'export_report.json'):
            x=replay(EXPORT/folder/(row['name']+'.glb'),bones,cal['native_unit_to_m'],plan)
            if x['samples']!=row['frames']: raise ValueError(row['name'])
            x['view'] = 'FPP' if folder in ('weapon','reload','player_fpp') else 'TPP'
            x['source_category'] = folder
            clips.append(x)
    hands=[h for c in clips for h in c['hands'].values()]
    summary={'clips':len(clips),'samples':sum(c['samples'] for c in clips),'by_view':{'FPP':sum(c['view']=='FPP' for c in clips),'TPP':sum(c['view']=='TPP' for c in clips)},'moving_holders_over_1mm':sum(h['holder_shift_from_start_mm']>1 for h in hands),'moving_finger_tracks_over_1deg':sum(a>1 for h in hands for a in h['rotation_from_first_deg'].values()),'max_length_error_m':max(t['max_length_error_m'] for h in hands for m in h['chains'].values() for t in m.values())}
    if not np.isfinite(summary['max_length_error_m']) or summary['max_length_error_m']>1e-7: raise ValueError(summary)
    out={'model':plan['model_id'],'scope':'FPP wrist-local bone endpoints, zero-based sample indices. Not skinning or weapon contact.','package_allowed':False,'summary':summary,'clips':clips}
    (REPORT/'grip_replay_mishty.json').write_text(json.dumps(out,indent=2,allow_nan=False),encoding='utf8'); print(summary)
    for c in clips:
        if c['clip'].endswith('rifle_empty_reload1'): print([(s,h['holder_shift_from_start_mm'],h['chains']['current']['index'],h['chains']['combined']['index']) for s,h in c['hands'].items()])

if __name__=='__main__': main()
