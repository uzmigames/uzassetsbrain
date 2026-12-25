import sys
from pathlib import Path
import unittest
import tempfile
import hashlib
import json
import numpy as np
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1]))
from regional_frames import hand_frame, placement, projected_bounds, yaw_points
from high_regions import inputs, generation_images, GENERATION_VIEWS, preserve_offline_source, verified_generation_views
import high_regions


class RegionalFrames(unittest.TestCase):
    def test_source_yaw_is_rigid_and_preserves_chirality(self):
        source=np.array([[0,0,0],[1,0,0],[0,1,0],[0,0,1]],float)
        rotated=yaw_points(source,180)
        np.testing.assert_allclose(rotated,source*[-1,-1,1],atol=1e-12)
        self.assertAlmostEqual(np.linalg.det(rotated[1:]-rotated[0]),1)
        np.testing.assert_allclose(np.linalg.norm(rotated[:,None]-rotated,axis=2),np.linalg.norm(source[:,None]-source,axis=2))

    def test_projected_midpoint_recentres_asymmetric_geometry(self):
        v=np.array([[0,0,0],[2,0,0],[0,4,1]],float)
        centre=(v.min(0)+v.max(0))/2
        right=np.array([1,1,0])/np.sqrt(2)
        up=np.array([0,0,1])
        mid,span=projected_bounds(v,centre,right,up)
        self.assertGreater(abs(mid[0]),.1)
        corrected=centre+right*mid[0]+up*mid[1]
        after,_=projected_bounds(v,corrected,right,up)
        np.testing.assert_allclose(after,[0,0],atol=1e-12)

    def test_offline_source_survives_original_removal(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'old.glb'
            source.write_bytes(b'glTF-fixture')
            dest,receipt=preserve_offline_source(source,Path(folder)/'new','head')
            source.unlink()
            self.assertEqual(dest.read_bytes(),b'glTF-fixture')
            self.assertEqual(receipt['sha256'],hashlib.sha256(dest.read_bytes()).hexdigest())

    def test_generation_views_keep_head_single_and_hand_multi(self):
        refs={k:k+'.png' for k in ('front','back','side','hand-palmar','hand-dorsal')}
        self.assertEqual(generation_images('head',refs),['front.png'])
        self.assertEqual(generation_images('hand-left',refs),['hand-palmar.png','hand-dorsal.png'])
        self.assertEqual(GENERATION_VIEWS['head'],('front',))

    def test_profile_source_changes_only_head_generation_input(self):
        refs={k:k+'.png' for k in ('front','back','side','hand-palmar','hand-dorsal')}
        self.assertEqual(generation_images('head',refs,'side'),['side.png'])
        self.assertEqual(generation_images('hand-left',refs,'side'),['hand-palmar.png','hand-dorsal.png'])
        with self.assertRaisesRegex(ValueError,'head generation view'):
            generation_images('head',refs,'unregistered')

    def test_offline_source_does_not_claim_requested_view_as_provenance(self):
        self.assertEqual(verified_generation_views({'offline_import':True},{'side':'side.png'},('side',)),{})

    def test_existing_journal_cannot_be_relabeled_with_new_view(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            front,side=root/'front.png',root/'side.png'
            front.write_bytes(b'front')
            side.write_bytes(b'side')
            record={'references':[{'path':'front.png','sha256':hashlib.sha256(front.read_bytes()).hexdigest()}]}
            with patch.object(high_regions.meshy_run,'ROOT',root):
                with self.assertRaisesRegex(ValueError,'journal references differ'):
                    verified_generation_views(record,{'side':str(side)},('side',))

    def test_head_only_repair_preserves_hand_and_all_review_views(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            base,hand,generated=root/'base.blend',root/'hand.glb',root/'head.glb'
            for path in (base,hand,generated):
                path.write_bytes(path.name.encode())
            refs={k:str(root/(k+'.png')) for k in ('front','back','side','hand-palmar','hand-dorsal')}
            from PIL import Image
            for path in refs.values():
                Image.new('RGB',(16,16)).save(path)
            out=root/'attempt'
            captured=[]

            def blender_stub(command, **kwargs):
                spec=json.loads((out/'high/input.json').read_text())
                captured.append(spec)
                report={'saved_reopened':True,'regions':{
                    region:{'renders':{k:{'image':v,'render':v} for k,v in job['views'].items()}}
                    for region,job in spec['jobs'].items()}}
                (out/'high/import-report.json').write_text(json.dumps(report))
                (out/'review').mkdir()
                for region in ('head','hand-left','hand-right'):
                    (out/'review'/('close-'+region+'.png')).write_bytes(b'fixture')

            generation_record={'id':'fixture','references':[{'path':'side.png',
                'sha256':hashlib.sha256(Path(refs['side']).read_bytes()).hexdigest()}]}
            with patch.object(high_regions,'inputs',return_value=refs), \
                 patch.object(high_regions.meshy_run,'ROOT',root), \
                 patch.object(high_regions.meshy_run,'generate',return_value=(generated,generation_record)) as generate, \
                 patch.object(high_regions.meshy_run,'figure_mask',return_value=np.ones((16,16),bool)), \
                 patch.object(high_regions.meshy_run,'board'), \
                 patch.object(high_regions.subprocess,'run',side_effect=blender_stub):
                high_regions.main(['--out',str(out),'--base',str(base),'--receipt','fixture.json',
                                   '--head-view','side','--hand-glb',str(hand),'--hand-yaw-deg','180'])
            self.assertEqual(generate.call_count,1)
            self.assertEqual(generate.call_args.args[1:3],('head',[refs['side']]))
            spec=captured[0]
            self.assertEqual(set(spec['jobs']['head']['views']),{'front','back','side'})
            self.assertEqual(spec['jobs']['head']['generation_views'],{'side':refs['side']})
            self.assertEqual(spec['jobs']['hand-left']['generation_views'],{})
            self.assertEqual(spec['hand_yaw_deg'],180)
            self.assertEqual(Path(spec['jobs']['hand-left']['glb']).read_bytes(),hand.read_bytes())
            self.assertEqual(spec['jobs']['hand-left']['source_provenance']['sha256'],
                             hashlib.sha256(hand.read_bytes()).hexdigest())

    def test_frame_and_rigid_scale(self):
        joints = {'hand_l':[1,0,1], 'index_01_l':[1,-.03,1.1], 'pinky_01_l':[1,.03,1.1]}
        tails = {'middle_03_l':[1.2,0,1]}
        origin, frame = hand_frame(joints,tails)
        self.assertAlmostEqual(np.linalg.det(frame),1)
        source = np.array([[-.2,-.1,-1],[.2,.1,1],[0,.1,.3]])
        target = source*.2@frame.T+origin
        fitted, receipt = placement(source,target,origin,frame)
        np.testing.assert_allclose(fitted,target)
        self.assertAlmostEqual(receipt['uniform_scale'],.2)
        for i,j in ((0,1),(1,2),(0,2)):
            self.assertAlmostEqual(np.linalg.norm(fitted[i]-fitted[j])/np.linalg.norm(source[i]-source[j]),.2)

    def test_regional_not_character_height(self):
        source=np.array([[-1,-1,0],[1,1,2]])
        target=np.array([[-.1,-.1,1.5],[.1,.1,1.8]])
        result,_=placement(source,target,np.zeros(3),np.eye(3))
        self.assertAlmostEqual(np.ptp(result[:,2]),.3)
        self.assertAlmostEqual(result[:,2].min(),1.5)

    def test_degenerate_rejected(self):
        with self.assertRaises(ValueError):
            placement([[0,0,0],[1,1,0]],[[0,0,0],[1,1,1]],np.zeros(3),np.eye(3))

    def test_receipt_rejects_changed_base_and_unpassed_status(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            base=root/'base.blend'
            base.write_bytes(b'donor')
            ref=root/'ref.png'
            ref.write_bytes(b'ref')
            record={'status':'pass','method':'unchanged_registered_regional_references','base':str(base),
                    'inputs':{str(base):hashlib.sha256(base.read_bytes()).hexdigest()},
                    'images':{k:{'path':str(ref),'sha256':hashlib.sha256(ref.read_bytes()).hexdigest()}
                              for k in ('front','back','side','hand-palmar','hand-dorsal')}}
            receipt=root/'receipt.json'
            receipt.write_text(json.dumps(record))
            self.assertEqual(len(inputs(receipt,base)),5)
            base.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'changed concept input'):
                inputs(receipt,base)
            record['status']='pending'
            receipt.write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError,'passed regional'):
                inputs(receipt,base)


if __name__=='__main__':
    unittest.main()
