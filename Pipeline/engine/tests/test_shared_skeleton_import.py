import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

class Properties:
    def __init__(self, **values): self.values = values
    def get_editor_property(self, key): return self.values.get(key)
    def set_editor_property(self, key, value): self.values[key] = value
    def get_path_name(self): return '/Engine/Transient.Pipeline'

class Skeleton: pass
class Mesh(Properties): pass

class SharedSkeletonImport(unittest.TestCase):
    def setUp(self):
        self.skeleton = Skeleton()
        self.mesh = Mesh(skeleton=self.skeleton)
        self.pipe = Properties(**{key: Properties() for key in (
            'common_meshes_properties','common_skeletal_meshes_and_animations_properties',
            'mesh_pipeline','material_pipeline','animation_pipeline')})
        task = Properties(imported_object_paths=['mesh'])
        fake = SimpleNamespace(Skeleton=Skeleton,SkeletalMesh=Mesh,
            load_asset=lambda path: self.mesh if path == 'mesh' else self.skeleton,
            InterchangeGenericAssetsPipeline=lambda:self.pipe,AssetImportTask=lambda:task,
            InterchangeForceMeshType=SimpleNamespace(IFMT_SKELETAL_MESH=1),
            ImportAssetParameters=SimpleNamespace,SoftObjectPath=lambda p:p,
            InterchangeManager=SimpleNamespace(get_interchange_manager_scripted=lambda:SimpleNamespace(
                import_asset=lambda destination,source,params:[self.mesh]),create_source_data=lambda p:p))
        path = Path(__file__).resolve().parents[1]/'engine_check_editor.py'
        nodes = [n for n in ast.parse(path.read_text()).body if isinstance(n,ast.FunctionDef)
                 and n.name in ('import_skeletal', 'save_asset')]
        self.scope = {'unreal':fake,'CONFIG':{},'OUT':Path('.'),'NAME':'Test','NAMESPACE':'/Game/Test',
                      'EAL':SimpleNamespace(save_loaded_asset=lambda asset, **kwargs:True),
                      'AT':SimpleNamespace(import_asset_tasks=lambda tasks:None)}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),self.scope)

    def test_shared_skeleton_explicit(self):
        self.assertIs(self.scope['import_skeletal']('/Game/Test/Skeleton'),self.mesh)
        common=self.pipe.values['common_skeletal_meshes_and_animations_properties'].values
        self.assertIs(common['skeleton'],self.skeleton)
        self.assertIs(common['try_auto_select_skeleton'],False)

    def test_default_unchanged(self):
        self.scope['import_skeletal']()
        self.assertEqual(self.pipe.values['common_skeletal_meshes_and_animations_properties'].values,{})

    def test_config_path(self):
        self.scope['CONFIG']['existing_skeleton']='/Game/Test/Skeleton'
        self.scope['import_skeletal']()
        self.assertIs(self.pipe.values['common_skeletal_meshes_and_animations_properties'].values['skeleton'],self.skeleton)

    def test_missing_or_wrong_asset_refused(self):
        self.skeleton=None
        with self.assertRaisesRegex(RuntimeError,'not a saved Skeleton'):
            self.scope['import_skeletal']('/Game/Missing')

    def test_importer_cannot_silently_change_skeleton(self):
        self.mesh.values['skeleton']=Skeleton()
        with self.assertRaisesRegex(RuntimeError,'did not retain'):
            self.scope['import_skeletal']('/Game/Test/Skeleton')

if __name__=='__main__': unittest.main()
