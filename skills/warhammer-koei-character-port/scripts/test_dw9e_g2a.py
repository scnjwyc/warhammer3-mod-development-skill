"""Offline curve/timebase checks using synthetic G2A resources and known math."""
import math
import struct
import unittest
from dw9e_g2a import Curve,G2A,rotation_quaternion

def resource(version='0500',bones=(21,),frames=30,fps=30):
    bone_info=bytearray();timings=bytearray();data=bytearray()
    for index,bone in enumerate(bones):
        shift=12 if version=='0500' else 14
        bone_info.extend(struct.pack('<I',(len(timings)<<shift)|(bone<<4)|1))
        # A single translation key at zero with four zero vector coefficients.
        timings.extend(struct.pack('<HHIH2x',1,1,index,0));data.extend(bytes(32))
    body=bone_info+timings+data
    return struct.pack('<8sIfII2I',('_A2G'+version).encode(),32+len(body),fps,
                       (len(bone_info)<<18)|frames,len(timings),0,0)+body

class G2ATests(unittest.TestCase):
    def test_both_verified_versions_and_missing_channels(self):
        for version in ['0400','0500']:
            clip=G2A(resource(version));self.assertEqual(clip.frame_count,30)
            self.assertEqual(clip.sample(21,0),dict(rotation=None,translation=[0.,0.,0.],scale=None))
            self.assertEqual(clip.sample(99,4),dict(rotation=None,translation=None,scale=None))

    def test_bone_id_bank_wrap_is_version_specific(self):
        self.assertEqual(set(G2A(resource('0500',(255,1))).bones),{255,257})
        self.assertEqual(set(G2A(resource('0400',(1023,1))).bones),{1023,1025})

    def test_exp_map_rotation_uses_column_xyzw(self):
        actual=rotation_quaternion([0,math.pi,0])
        for value,expected in zip(actual,[0,1,0,0]):self.assertAlmostEqual(value,expected,places=6)
        self.assertEqual(rotation_quaternion([0,0,0]),[0,0,0,1])

    def test_linear_curve_and_terminal_frame_hold(self):
        curve=Curve(1,[0,10],[((2,4,6),(10,20,30),(0,0,0),(0,0,0)),
                             ((12,24,36),(0,0,0),(0,0,0),(0,0,0))],20)
        self.assertEqual(curve.sample(5),[7,14,21])
        self.assertEqual(curve.sample(10),[12,24,36])
        self.assertEqual(curve.sample(50),curve.sample(19))

    def test_resample_preserves_duration_and_last_source_frame(self):
        clip=G2A(resource(frames=30,fps=30));samples=clip.sample_frames(21,60)
        self.assertEqual(len(samples),60)
        self.assertAlmostEqual(samples[-1]['time'],59/60)
        self.assertEqual(clip.sample(21,100),clip.sample(21,29))

    def test_rejects_resource_length_and_format_mismatch(self):
        raw=bytearray(resource());raw[0]=0
        with self.assertRaises(ValueError):G2A(raw)
        raw=bytearray(resource());struct.pack_into('<I',raw,8,len(raw)+1)
        with self.assertRaises(ValueError):G2A(raw)

if __name__=='__main__':unittest.main()
