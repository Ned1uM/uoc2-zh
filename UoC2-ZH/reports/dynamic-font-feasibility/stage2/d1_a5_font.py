"""Build D1 Alpha 5 exact rules, with the scale selected separately for each compound."""

import d1_a3_double as double
import d1_a3_font as a3
import d1_a4_font as a4


FAMILY = "UoC2D1Serif5"
POSTSCRIPT = FAMILY + "-Bold"
VERSION = "0.5"


def subset(source):
    return a3.subset(source, family=FAMILY, version=VERSION, alpha=5)


def build(control, plans, lines, offsets):
    """Return the font, outline state for direct proof, and compound aliases."""
    sizes = {text: plans[text][0] for text in lines}
    return a4.build(control, plans, lines, offsets, postscript=POSTSCRIPT, line_options={"design": sizes})


def audit(actual, lines, aliases, plans):
    """Independently replay every compound at its chosen, proportional size."""
    sizes = {text: plans[text][0] for text in lines}
    return double.audit(actual, lines, aliases, design=sizes, descent=a4.DESCENT)
