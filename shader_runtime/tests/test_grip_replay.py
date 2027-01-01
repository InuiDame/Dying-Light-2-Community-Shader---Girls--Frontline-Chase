import unittest
from pathlib import Path
from src.weapon_grip_channel_report import clip_report, angle
from src.animation_channel_report import build_channel_report

class GripTests(unittest.TestCase):
    p = Path(__file__).parents[2]/'work/animation_exports/weapon/m_fpp_ball_weapon_hide.glb'
    def test_times(self):
        x=clip_report(self.p)
        self.assertEqual(x['frames'],61)
        self.assertEqual(len(x['finger_root_channels']),10)
        self.assertEqual(x['handholder_channels'],['l_handholder','r_handholder'])
    def test_double_cover(self):
        self.assertAlmostEqual(angle([0,0,0,1],[0,0,0,-1]),0)
        self.assertAlmostEqual(angle([0,0,0,1],[0,0,1,1]),90)
    def test_sides(self):
        p={'model_id':'mishty_01','status':'plan_ready_no_geometry_warp','finger_chains':{'index':{'dl2':['finger10']}}}
        x=build_channel_report(p,{'x':self.p})['clips']['x']['finger_root_coverage']
        self.assertEqual(x['present'],['l_finger10','r_finger10'])
