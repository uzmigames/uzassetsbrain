import unittest
from types import SimpleNamespace as NS
from Pipeline.retopology.single_set_contract import check_options, signatures, cyclic


def options(**values):
    defaults = dict(single_set='Outfit', method='decimate', thin_sheet=True, unwrap='xatlas', resolution=4096,
                    remesh_from=None, cull_distance=0, cull_hidden='', project_max=0, refine_small=0,
                    material_groups='', max_island_share=0, min_density=100000, set_occupancy=0.01)
    defaults.update(values)
    return NS(**defaults)


def mesh():
    return NS(attributes={'id_layer': NS(domain='FACE', data_type='INT', data=[NS(value=7)])},
              color_attributes={'ID': NS(domain='CORNER', data=[NS(color=(1.,0.,0.,1.)) for _ in range(3)])},
              polygons=[NS(index=0, vertices=[0,1,2], loop_indices=[0,1,2])],
              vertices=[NS(co=p) for p in [(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)]],
              uv_layers=NS(active=NS(data=[NS(uv=p) for p in [(0.,0.),(1.,0.),(0.,1.)]])))


class SingleSetContractTests(unittest.TestCase):
    def test_valid_options_ignore_density_and_occupancy(self):
        check_options(options())
        check_options(options(single_set=None, method='quadriflow'))

    def test_non_garment_and_geometry_repair_modes_refused(self):
        for key, value in [('method','voxel-decimate'),('thin_sheet',False),('unwrap','xatlas-pages'),
                           ('resolution',2048),('remesh_from','proxy.blend'),('cull_distance',.01),
                           ('cull_hidden','16:1'),('project_max',.01),('refine_small',10),
                           ('material_groups','Cloth=A'),('max_island_share',4),('single_set','../Outfit')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_options(options(**{key:value}))

    def test_corner_pairing_and_face_ids_are_part_of_signature(self):
        m=mesh(); base=signatures(m)
        m.uv_layers.active.data[0].uv=(0.,1.)
        m.uv_layers.active.data[2].uv=(0.,0.)
        changed=signatures(m)
        self.assertEqual(base['geometry_id_sha256'],changed['geometry_id_sha256'])
        self.assertNotEqual(base['per_corner_uv_id_sha256'],changed['per_corner_uv_id_sha256'])
        m.attributes['id_layer'].data[0].value=8
        self.assertNotEqual(base['geometry_id_sha256'],signatures(m)['geometry_id_sha256'])

    def test_cyclic_corner_rotation_keeps_winding(self):
        self.assertEqual(cyclic([1,2,3]),cyclic([2,3,1]))
        self.assertNotEqual(cyclic([1,2,3]),cyclic([1,3,2]))

    def test_missing_id_layer_refused(self):
        m=mesh();m.attributes={}
        with self.assertRaises(ValueError):signatures(m)


if __name__=='__main__':unittest.main()
