"""Boundary controls kept separate from real titles and width selection."""

TARGET = '第101“的里雅斯特”摩托化步兵师'
PROBES = {
    'exact': (TARGET, 'extra'),
    'known_prefix': ('第' + TARGET, 'control'),
    'known_suffix': (TARGET + '师', 'control'),
    'ascii_prefix': ('A' + TARGET, 'control'),
    'ascii_suffix': (TARGET + 'A', 'control'),
    'space_prefix': (' ' + TARGET, 'control'),
    'space_suffix': (TARGET + ' ', 'control'),
    'new_codepoint_prefix': ('\U0010FFFF' + TARGET, 'control'),
    'new_codepoint_suffix': (TARGET + '\U0010FFFF', 'control'),
    'repeat': (TARGET + TARGET, 'control'),
    'mixed': ('A' + TARGET + 'A', 'control'),
    'rtl_prefix': ('\u05D0' + TARGET, 'control'),
    'rtl_suffix': (TARGET + '\u0627', 'control'),
    'other_run_prefix': ('\U0001F600' + TARGET, 'control'),
    'truncated': (TARGET[:-1], 'control'),
    'first_piece': (TARGET[:8], 'control'),
    'second_piece': (TARGET[8:], 'control'),
    'embedded_space': (TARGET[:8] + ' ' + TARGET[8:], 'control'),
    'variation_selector_suffix': (TARGET + '\uFE0F', 'control'),
    'joiner_prefix': ('\u200D' + TARGET, 'control'),
    'zero_width_suffix': (TARGET + '\u200B', 'control'),
    'nonjoining_prefix': ('\u200C' + TARGET, 'control'),
}

# Nested target titles belong to the positive suite, so their exact matches
# can never be mistaken for an accidental activation by the shorter target.
NESTED = {
    TARGET: 'extra',
    'A' + TARGET: 'narrow',
    TARGET + 'A': 'narrow',
    '  ' + TARGET[:8] + '  ' + TARGET[8:] + ' ': 'narrow',
}
