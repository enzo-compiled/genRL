import copy
import tempfile
import unittest
from pathlib import Path

import numpy as np
from gymnasium.utils.env_checker import check_env

from genrl.agent.masked_dqn import MaskedDQN, RowPolicy
from genrl.env.repeat_env import RepeatResolutionEnv
from genrl.graph.evidence_case import Candidate, ZoneSpec, load_evidence_case
from genrl.reference.verifier import OrientedSegment, Placement


class EvidenceIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.gfa = self.write("graph.gfa", "S\ta\tAAAA\nS\tb\tCCCC\nS\tc\tGGGG\nL\ta\t+\tb\t+\t0M\nL\ta\t+\tc\t+\t0M\n")
        self.gaf = self.write("reads.gaf", "r1\t8\t0\t8\t+\t>a>b\t8\t0\t8\t8\t8\t60\n")
        self.fasta = self.write("reference.fa", ">chr\n" + "A" * 24 + "\n")
        self.hic = self.write("hic.tsv", "node_a\tnode_b\tcontacts\na\tb\t0\na\tc\t10\n")
        self.zones = (ZoneSpec("z", "a", (
            Candidate(OrientedSegment("a", "+"), OrientedSegment("b", "+")),
            Candidate(OrientedSegment("a", "+"), OrientedSegment("c", "+")),
        )),)
        self.placements = {"a": [Placement("chr", 0, 4, "+")],
                           "b": [Placement("chr", 4, 8, "+")],
                           "c": [Placement("chr", 16, 20, "+")]}

    def write(self, name, content):
        path = self.path / name
        path.write_text(content)
        return path

    def make_case(self, **overrides):
        args = dict(gfa_path=self.gfa, gaf_path=self.gaf, reference_path=self.fasta,
                    zones=self.zones, coverage={"a": 10}, unique_coverage=10,
                    ont_n50=10, placements=self.placements, max_gap=0, max_overlap=0,
                    hic_path=self.hic, hic_scale=10)
        args.update(overrides)
        return load_evidence_case(**args)

    def test_features_reward_reset_and_non_destructive(self):
        files_before = {path: path.read_bytes() for path in (self.gfa, self.gaf, self.hic, self.fasta)}
        case = self.make_case()
        env = RepeatResolutionEnv(scenario="evidence", evidence_case=case)
        check_env(env, skip_render_check=True)
        obs, info = env.reset(seed=5)
        self.assertEqual(obs.shape, (8, 8))
        np.testing.assert_array_equal(info["action_mask"], obs[:, 0])
        np.testing.assert_allclose(obs[0], [1, 0.1, 0.08, np.tanh(0.1), 1, 0.2, 1, 1], rtol=1e-6)
        before = copy.deepcopy(env.zones)
        _, invalid_reward, _, _, _ = env.step(7)
        self.assertEqual(invalid_reward, -0.55)
        self.assertEqual(env.zones, before)
        _, reward, terminated, truncated, info = env.step(0)
        self.assertTrue(terminated)
        self.assertFalse(truncated)
        self.assertEqual(info["join_status"], "compatible")
        self.assertEqual((info["continuity_before"].n50, info["continuity_after"].n50), (4, 8))
        self.assertAlmostEqual(info["continuity_delta"], 1 / 3)
        self.assertAlmostEqual(reward, 1 + .5 + 1 / 3 - .05)
        self.assertEqual(len(case.graph.links), 2)
        self.assertEqual(files_before, {path: path.read_bytes() for path in files_before})
        restored, _ = env.reset(seed=5)
        np.testing.assert_array_equal(obs, restored)
        self.assertEqual(env.history, [])

    def test_incompatible_and_indeterminate(self):
        self.write("reads.gaf", "r1\t8\t0\t8\t+\t>a>c\t8\t0\t8\t8\t8\t60\n")
        case = self.make_case()
        env = RepeatResolutionEnv(scenario="evidence", evidence_case=case)
        env.reset()
        _, reward, _, _, info = env.step(0)
        self.assertEqual(info["join_status"], "incompatible")
        self.assertAlmostEqual(reward, .5 + 1 / 3 - 8 - .05)
        case = self.make_case(placements={"a": self.placements["a"]}, hic_path=None, hic_scale=None)
        env = RepeatResolutionEnv(scenario="evidence", evidence_case=case)
        obs, _ = env.reset()
        self.assertEqual((obs[0, 6], obs[0, 7]), (0, 0))
        _, reward, _, _, info = env.step(0)
        self.assertEqual(info["join_status"], "indeterminada")
        self.assertAlmostEqual(reward, .5 + 1 / 3 - .05)

    def test_ambiguous_evidence_is_not_double_counted(self):
        row = "same\t8\t0\t8\t+\t>a>b\t8\t0\t8\t8\t8\t60\n"
        self.write("reads.gaf", row + row)
        case = self.make_case(hic_path=None, hic_scale=None)
        env = RepeatResolutionEnv(scenario="evidence", evidence_case=case)
        obs, _ = env.reset()
        self.assertEqual(obs[0, 3], 0)
        self.assertEqual(obs[0, 4], 0)

    def test_incomplete_continuity_and_invalid_configuration(self):
        self.write("graph.gfa", "S\ta\tAAAA\nS\tb\tCCCC\nS\tc\tGGGG\nL\ta\t+\tb\t+\t*\nL\ta\t+\tc\t+\t0M\n")
        self.write("reads.gaf", "")
        case = self.make_case(hic_path=None, hic_scale=None)
        env = RepeatResolutionEnv(scenario="evidence", evidence_case=case)
        env.reset()
        _, reward, _, _, info = env.step(0)
        self.assertEqual(info["continuity_after"].status, "indeterminada")
        self.assertIsNone(info["continuity_delta"])
        self.assertAlmostEqual(reward, 1 + .5 - .05)
        with self.assertRaises(ValueError):
            self.make_case(unique_coverage=0)
        with self.assertRaises(ValueError):
            self.make_case(coverage={})
        with self.assertRaises(ValueError):
            RepeatResolutionEnv(scenario="evidence")

    def test_inconsistent_gaf_length_is_rejected(self):
        self.write("reads.gaf", "r1\t8\t0\t8\t+\t>a>b\t9\t0\t9\t8\t8\t60\n")
        with self.assertRaisesRegex(ValueError, "Longitud GAF inconsistente"):
            self.make_case()

    def test_partial_support_requires_both_sides_of_overlap(self):
        self.write("graph.gfa", "S\ta\tAACCGG\nS\tb\tGGTACC\nS\tc\tGGATCC\n"
                   "L\ta\t+\tb\t+\t2M\nL\ta\t+\tc\t+\t2M\n")
        self.write("reads.gaf",
                   "span\t4\t0\t4\t+\t>a>b\t10\t3\t7\t4\t4\t60\n"
                   "overlap\t2\t0\t2\t+\t>a>c\t10\t4\t6\t2\t2\t60\n"
                   "end\t3\t0\t3\t+\t>a>c\t10\t3\t6\t3\t3\t60\n"
                   "mismatch\t4\t0\t4\t+\t>a>c\t10\t3\t7\t3\t4\t60\n")
        args = dict(hic_path=None, hic_scale=None)
        old_case = self.make_case(**args)
        new_case = self.make_case(**args, support_mode="partial")
        self.assertEqual(old_case.zones[0][1][2], 0)
        self.assertAlmostEqual(new_case.zones[0][1][2], np.tanh(0.1))
        self.assertEqual(new_case.zones[0][1][3], 1)
        self.assertEqual(new_case.zones[0][3], self.zones[0].candidates[0])

    def test_exact_join_overlap_is_opt_in(self):
        self.write("graph.gfa", "S\ta\tAACCGG\nS\tb\tGGTACC\nS\tc\tGGATCC\n"
                   "L\ta\t+\tb\t+\t2M\nL\ta\t+\tc\t+\t2M\n")
        self.write("reads.gaf", "")
        placements = {"a": [Placement("chr", 0, 6, "+")],
                      "b": [Placement("chr", 6, 12, "+")]}
        args = dict(placements=placements, max_overlap=2, hic_path=None, hic_scale=None)
        for mode, expected in (("tolerant", "compatible"), ("exact", "incompatible")):
            env = RepeatResolutionEnv(scenario="evidence",
                                      evidence_case=self.make_case(**args, join_overlap_mode=mode))
            env.reset()
            self.assertEqual(env.step(0)[4]["join_status"], expected)
        placements["b"] = [Placement("chr", 4, 10, "+")]
        env = RepeatResolutionEnv(scenario="evidence",
                                  evidence_case=self.make_case(**args, join_overlap_mode="exact"))
        env.reset()
        self.assertEqual(env.step(0)[4]["join_status"], "compatible")

    def test_masked_training_on_evidence_case(self):
        env = RepeatResolutionEnv(scenario="evidence", evidence_case=self.make_case())
        model = MaskedDQN(RowPolicy, env, learning_starts=5, seed=3)
        model.learn(40)
        obs, info = env.reset()
        for deterministic, exploration in ((False, 1.0), (True, 0.0)):
            model.exploration_rate = exploration
            action, _ = model.predict(obs, deterministic=deterministic)
            self.assertEqual(info["action_mask"][int(action)], 1)


if __name__ == "__main__":
    unittest.main()
