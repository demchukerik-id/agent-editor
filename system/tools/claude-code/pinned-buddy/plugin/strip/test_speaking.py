"""Tests for the strip's speaking animation (characters spray off the mascot while its agent talks).
Run: python3 plugin/strip/test_speaking.py   (loads strip.py's functions without starting it)"""
import json, os, random, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'strip.py')).read()
src = src[:src.rindex('\nmain()')]
argv, sys.argv = sys.argv, ['strip.py', '/x/chat-1.json', '%0']   # strip.py reads its pin file and pane from argv
S = {'__name__': 'strip', '__file__': os.path.join(HERE, 'strip.py')}
exec(compile(src, 'strip.py', 'exec'), S)
sys.argv = argv

# A 4-row mascot as the pin keeps it: color escapes around quadrant glyphs.
IDLE = ['\x1b[0m    \x1b[38;2;1;2;3m▗▄▖\x1b[0m    ', '\x1b[0m  \x1b[38;2;1;2;3m▗▟▗█▖▙▖\x1b[0m  ',
        '\x1b[0m  \x1b[38;2;1;2;3m▛▛▛▀▜▜▜\x1b[0m  ', '\x1b[0m     \x1b[38;2;1;2;3m▀\x1b[0m     ']


class Speaking(unittest.TestCase):
    def setUp(self):
        random.seed(3)
        S['SPEECH'][0] = None

    def start(self, env):
        S['SPEECH'][0] = {'t0': time.time(), 'step': 0.04, 'env': env, 'end': time.time() + 99,
                          'parts': [], 'prev': 0.0, 'last': 0.0, 'ticks': 0}

    def test_cells_of_reads_the_mascot(self):
        self.assertEqual([''.join('#' if o else '.' for o in r) for r in S['cells_of'](IDLE)],
                         ['....###....', '..#######..', '..#######..', '.....#.....'])

    def test_characters_never_cover_the_mascot_or_leave_the_rows(self):
        """2026-11-25: a character thrown upward started on row -1, which the terminal drew on row 1, over the mascot."""
        occ = S['cells_of'](IDLE)
        seen = 0
        for i in range(600):
            self.start([0.1, 0.9] * 400)
            S['SPEECH'][0]['t0'] = time.time() - (i % 2) * 0.04
            S['SPEECH'][0]['parts'] = getattr(self, 'parts', [])
            S['speech_tick'](occ, 13)
            self.parts = S['SPEECH'][0]['parts']
            for (r, c) in S['speech_cells'](occ, 13):
                seen += 1
                self.assertTrue(0 <= r < 4 and 0 <= c < 13, (r, c))
                self.assertFalse(c < len(occ[r]) and occ[r][c], (r, c))
        self.assertGreater(seen, 50)

    def test_loud_syllable_throws_a_fan_of_three_from_one_point(self):
        occ = S['cells_of'](IDLE)
        self.start([0.95] * 10)
        S['SPEECH'][0]['prev'] = 0.1
        S['speech_tick'](occ, 13)
        parts = S['SPEECH'][0]['parts']
        self.assertEqual(len(parts), 3)
        self.assertTrue(all(p['chars'] == S['FAN'] for p in parts))

    def test_quiet_clip_throws_nothing_and_the_clip_end_stops_it(self):
        occ = S['cells_of'](IDLE)
        self.start([0.1] * 10)
        S['speech_tick'](occ, 13)
        self.assertEqual(S['SPEECH'][0]['parts'], [])
        S['SPEECH'][0]['end'] = time.time() - 1
        S['speech_tick'](occ, 13)
        self.assertIsNone(S['SPEECH'][0])

    def test_only_this_chats_clip_is_read(self):
        with tempfile.TemporaryDirectory() as d:
            S['SPEAK_FILE'] = os.path.join(d, 'speaking.json')
            json.dump({'session': 'other', 't': time.time(), 'step': 0.04, 'env': [0.5]}, open(S['SPEAK_FILE'], 'w'))
            S['read_speech']()
            self.assertIsNone(S['SPEECH'][0])
            json.dump({'session': 'chat-1', 't': time.time(), 'step': 0.04, 'env': [0.5] * 25}, open(S['SPEAK_FILE'], 'w'))
            S['read_speech']()
            self.assertAlmostEqual(S['SPEECH'][0]['end'] - S['SPEECH'][0]['t0'], 1.3, places=2)
            os.remove(S['SPEAK_FILE'])                      # the clip ended: the worker removed it
            S['read_speech']()
            self.assertIsNone(S['SPEECH'][0])


if __name__ == '__main__':
    unittest.main(verbosity=1)
