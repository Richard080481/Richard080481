import re
import unittest
import xml.etree.ElementTree as ET

from grow_snake import KEYFRAMES, grow_svg


SVG = '''<svg xmlns="http://www.w3.org/2000/svg"><style>
.s{animation:none linear 500ms infinite}
@keyframes s0{0%{transform:translate(0px,0px)}40%{transform:translate(0px,32px)}80%{transform:translate(32px,32px)}}
.s.s0{transform:translate(0px,0px);animation-name:s0}
.s.s1{transform:translate(16px,0px);animation-name:s1}
@keyframes c0{19.99%{fill:var(--c1)}20.01%,100%{fill:var(--ce)}}
@keyframes c1{59.99%{fill:var(--c4)}60.01%,100%{fill:var(--ce)}}
</style><rect class="s s0" x="0.8" y="0.8" width="14.4" height="14.4"/>
<rect class="s s1" x="2" y="2" width="12" height="12"/></svg>'''


class GrowthTests(unittest.TestCase):
    def test_one_segment_per_block_and_exact_growth_time(self):
        result = grow_svg(SVG)
        ET.fromstring(result)
        self.assertEqual(result.count('class="s g'), 2)
        animations = dict(KEYFRAMES.findall(result))
        self.assertEqual(animations['v2'], '0%{opacity:0}20%{opacity:1}100%{opacity:1}')
        self.assertEqual(animations['v3'], '0%{opacity:0}60%{opacity:1}100%{opacity:1}')
        self.assertIn('steps(1,end) infinite', result)
        # Tail follows the head two steps later, including around the corner.
        self.assertIn('40%{transform:translate(0px,0px)}', animations['g2'])
        self.assertIn('80%{transform:translate(0px,32px)}', animations['g2'])
        self.assertIn('100%{transform:translate(16px,32px)}', animations['g2'])
        self.assertLess(result.index('class="s g2"'), result.index('class="s s0"'))

    def test_no_contributions_preserves_original(self):
        empty = re.sub(r'@keyframes c[01]\{(?:[^{}]|\{[^{}]*\})*\}', '', SVG)
        self.assertEqual(grow_svg(empty), empty)

    def test_rejects_unknown_format_and_duplicate_processing(self):
        with self.assertRaises(ValueError):
            grow_svg('<svg/>')
        with self.assertRaises(ValueError):
            grow_svg(grow_svg(SVG))


if __name__ == '__main__':
    unittest.main()
