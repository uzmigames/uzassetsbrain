import copy
import math
import unittest
from Pipeline.engine.rom_contract import POSES, mapped, matrix, mul, inverse, targets, quaternion, errors, validate_source_link


class ROMContract(unittest.TestCase):
    def test_source_link_rejects_unrelated_rig_or_missing_export_lineage(self):
        validate_source_link('rig','rig')
        with self.assertRaises(ValueError): validate_source_link('other','rig')
        valid={'source_rig_sha256':'rig','source_rig_sha256_after':'rig','source_rig_unchanged':True,'fbx_sha256':'fbx'}
        validate_source_link('rig','fbx',valid)
        for key in valid:
            bad=dict(valid); del bad[key]
            with self.subTest(key=key),self.assertRaises(ValueError): validate_source_link('rig','fbx',bad)
        with self.assertRaises(ValueError): validate_source_link('other','fbx',valid)
        with self.assertRaises(ValueError): validate_source_link('rig','other',valid)

    def fixture(self):
        identity=matrix([0,0,0],[0,0,0,1])
        child=matrix([0,0,1],[0,0,0,1])
        payload={'schema':'engine-rom-v1','bones':{'root':{'parent':None,'rest_world_m':identity},
                  'bone':{'parent':'root','rest_world_m':child}},'poses':{}}
        for i,p in enumerate(POSES):
            payload['poses'][p]={'world_m':{'root':identity,'bone':matrix([i*.01,0,1],[0,0,math.sin(i*.1),math.cos(i*.1)])}}
        # Imported bone axes differ from Blender's bind axes, as the FBX exporter permits.
        imported={'root':{'parent':None,'translation_cm':[0,0,0],'rotation_xyzw':[0,0,0,1],'scale':[1,1,1]},
                  'bone':{'parent':'root','translation_cm':[0,0,100],'rotation_xyzw':[0,0,1,0],'scale':[1,1,1]}}
        return payload,imported

    def test_bind_roll_mapping_and_units(self):
        p,i=self.fixture(); result=targets(p,i)
        self.assertAlmostEqual(result['fist']['world']['bone'][0][3],6)
        self.assertLess(errors(result['rest']['world']['bone'],matrix([0,0,100],[0,0,1,0]))[1],1e-6)
        for pose in result.values():
            local=pose['local']['bone']; rebuilt=mul(pose['world']['root'],local)
            self.assertLess(max(errors(rebuilt,pose['world']['bone'])),1e-6)
            self.assertLess(max(errors(matrix([local[n][3] for n in range(3)],quaternion(local)),local)),1e-6)

    def test_mapping_reflection_translation(self):
        m=mapped(matrix([1,2,3],[0,0,0,1]))
        self.assertEqual([m[n][3] for n in range(3)],[100,-200,300])

    def test_float32_quaternion_norm_does_not_invent_rotation(self):
        q=[0,0,math.sin(.4)*.999999,math.cos(.4)*.999999]
        m=matrix([0,0,0],q)
        self.assertLess(errors(m,m)[1],1e-7)

    def test_nonfinite_and_malformed_trs_rejected(self):
        for index in range(3):
            for bad in (float('nan'),float('inf'),float('-inf')):
                values=[[0,0,0],[0,0,0,1],[1,1,1]]
                values[index][0]=bad
                with self.subTest(index=index,bad=bad),self.assertRaises(ValueError): matrix(*values)
        with self.assertRaises(ValueError): matrix([0,0,0],[0,0,0,1],[])

    def test_refuses_rest_hierarchy_scale_root_inert_missing(self):
        for case in ('rest','hierarchy','scale','root','inert','missing'):
            p,i=self.fixture()
            if case=='rest': i['bone']['translation_cm'][0]=1
            if case=='hierarchy': i['bone']['parent']=None
            if case=='scale': i['bone']['scale'][0]=2
            if case=='root': p['poses']['fist']['world_m']['root']=matrix([1,0,0],[0,0,0,1])
            if case=='inert': p['poses']['fist']=copy.deepcopy(p['poses']['rest'])
            if case=='missing': del p['poses']['fist']
            with self.subTest(case=case),self.assertRaises(ValueError): targets(p,i)


    def test_rom_eye_stays_in_front_and_a_serpent_is_seen_whole_from_the_side_and_above(self):
        from Pipeline.engine.rom_contract import rom_eye, view_distance
        size=[90,170,60]
        for pose_set in ('humanoid','quadruped','tailed_biped'):
            self.assertEqual(rom_eye(pose_set,size),(0.0,view_distance(size),0.0))
        eye=rom_eye('serpent',size); d=math.sqrt(sum(a*a for a in eye)); back=[a/d for a in eye]
        self.assertTrue(eye[0]>0 and eye[1]>0 and eye[2]>0)
        flat=math.hypot(back[0],back[1]); right=(-back[1]/flat,back[0]/flat,0); up=(-back[2]*back[0]/flat,-back[2]*back[1]/flat,flat)
        dot=lambda a,b: sum(x*y for x,y in zip(a,b)); fill=0
        for i in range(8):
            c=[size[k]/2*(1 if i>>k&1 else -1) for k in range(3)]; depth=d-dot(c,back)
            fill=max(fill,abs(dot(c,right))/depth*55/12,abs(dot(c,up))/depth*55/18)
        self.assertAlmostEqual(fill,0.92)

    def test_mapped_takes_the_rounding_out_of_a_bone_that_hangs_straight_down(self):
        m=mapped([[1,4e-5,0,1],[0,1,0,2],[0,0,1,3],[0,0,0,1]])
        self.assertEqual([r[3] for r in m],[100,-200,300,1])
        self.assertLess(max(abs(sum(m[k][i]*m[k][j] for k in range(3))-(i==j)) for i in range(3) for j in range(3)),1e-12)
        with self.assertRaises(ValueError): mapped([[1,4e-3,0,1],[0,1,0,2],[0,0,1,3],[0,0,0,1]])


if __name__=='__main__': unittest.main()
