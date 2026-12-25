"""Pure manifest validation tests; no asset mutation."""
import copy
import unittest
import numpy as np
from assembled_high_blender import similarity, validate, fixed_view


def fixture():
    camera = {'location': [0,-4,1], 'target': [0,0,1], 'ortho_scale': 2,
              'resolution': [64,96], 'calibration_evidence': 'fixture known metre coordinates'}
    return {'schema':'assembled-high-v1', 'character_height_m':1.76,
            'canonical_camera':camera, 'inventory':['part'],
            'parts':[{'id':'part','source_status':'failed historical source',
                      'instances':[{'name':'part','object':'Cube','placement':np.eye(4).tolist(),
                                    'side':'center','slot':'fixture','attachment':'origin','evidence':'fixture'}]}],
            'closes':[dict(camera,name='joint')]}


class Validation(unittest.TestCase):
    def test_uniform_rotation_translation(self):
        a=np.eye(4); a[:3,:3]=[[0,-2,0],[2,0,0],[0,0,2]]; a[:3,3]=[1,2,3]
        self.assertTrue(np.array_equal(similarity(a),a))

    def test_reject_deformation_reflection_and_nan(self):
        for diagonal in ([1,2,1,1],[-1,1,1,1],[0,0,0,1],[1,1,float('nan'),1]):
            with self.assertRaises(ValueError): similarity(np.diag(diagonal))
        a=np.eye(4); a[0,1]=.1
        with self.assertRaises(ValueError): similarity(a)

    def test_inventory_complete(self):
        m=fixture(); validate(m); m['inventory'].append('missing')
        with self.assertRaises(ValueError): validate(m)

    def test_no_implicit_camera_or_close(self):
        m=fixture(); m['closes']=[]
        with self.assertRaises(ValueError): validate(m)
        m=fixture(); m['canonical_camera']['calibration_evidence']=''
        with self.assertRaises(ValueError): validate(m)

    def test_duplicate_instance(self):
        m=fixture(); m['parts'][0]['instances'] *= 2
        with self.assertRaises(ValueError): validate(m)

    def test_cut_needs_map_hash_and_rule(self):
        m=fixture(); m['parts'][0]['instances'][0]['cut']={'map':'derived/x.npz','map_sha256':'ab','rule':'covered'}
        validate(m)
        for missing in ('map','map_sha256','rule'):
            m=fixture(); cut={'map':'derived/x.npz','map_sha256':'ab','rule':'covered'}; cut[missing]=''
            m['parts'][0]['instances'][0]['cut']=cut
            with self.assertRaises(ValueError): validate(m)

    def test_fixed_view_has_no_geometry_input(self):
        c=fixture()['canonical_camera']
        v=fixed_view(c,[1,1,0])
        self.assertEqual(v['target'],c['target'])
        self.assertEqual(v['ortho_scale'],c['ortho_scale'])
        self.assertEqual(v['resolution'],c['resolution'])
        self.assertAlmostEqual(np.linalg.norm(np.array(v['location'])-v['target']),4)


if __name__=='__main__': unittest.main()
