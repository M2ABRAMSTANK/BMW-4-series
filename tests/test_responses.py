import glob
import os
import pytest
from pathlib import Path

# These will be imported from the schemas repository
from schemas.python.json_formatter import format_file
from schemas.python.signals_testing import find_test_yaml_files, register_test_classes

REPO_ROOT = Path(__file__).parent.parent.absolute()
TEST_CASES_DIR = os.path.join(Path(__file__).parent, 'test_cases')

# Find all test files grouped by model year
test_files_by_year = find_test_yaml_files(TEST_CASES_DIR)

# Register test classes dynamically
register_test_classes(test_files_by_year)

def get_json_files():
    """Get all JSON files from the signalsets/v3 directory."""
    signalsets_path = os.path.join(REPO_ROOT, 'signalsets', 'v3')
    json_files = glob.glob(os.path.join(signalsets_path, '*.json'))
    # Convert full paths to relative filenames
    return [os.path.basename(f) for f in json_files]

@pytest.mark.parametrize("test_file",
    get_json_files(),
    ids=lambda x: x.split('.')[0].replace('-', '_')  # Create readable test IDs
)
def test_formatting(test_file):
    """Test signal set formatting for all vehicle models in signalsets/v3/."""
    signalset_path = os.path.join(REPO_ROOT, 'signalsets', 'v3', test_file)

    # Only the exact reviewed research views may share bits with their raw bytes.
    # Both layers must independently pass the standard overlap check.
    from schemas.python.overlapping_signals import check_overlapping_signals
    import json
    formatted, _ = format_file(signalset_path, return_overlaps=True)
    raw = json.loads(formatted)
    views = json.loads((REPO_ROOT / 'tests/tg_reference_aliases.json').read_text()) if test_file == 'default.json' else {}
    decoded = []
    for c in raw['commands']:
        key = '|'.join((c['hdr'], c.get('eax', ''), ''.join(k+v for k,v in c['cmd'].items())))
        if key not in views or c.get('filter') != {'years': [2019]}:
            continue
        view = views.pop(key)
        layer = view if isinstance(view, list) else [view]
        assert c['filter'] == {'years': [2019]} and c['hdr'] == '6F1'
        assert c['eax'] in ('12', '29', '30', '40', '56', '5E') and c['rax'] == '6' + c['eax']
        assert c['fcm1'] is True
        for signal in layer:
            c['signals'].remove(signal)
        width = len(c['signals'])
        layout = [(s['fmt'].get('bix', 0), s['fmt']['len']) for s in layer]
        decoded.append(dict(c, signals=layer))
        if c.get('dbg'):
            expected = {
                '6F1|12|22403B': [(0, 8), (56, 8)],
                '6F1|12|22404E': [(0, 16), (280, 16)],
                '6F1|29|22DBE5': [(0, 16)],
                '6F1|5E|22F150': [(0, 24)],
                '6F1|5E|22F18A': [(0, 24)],
            }
            assert layout == expected[key] and width == 1
            assert c['signals'][0]['id'] == f"4SERIES_DBG_{c['eax']}_{key[-4:]}_BYTE1"
            assert c['signals'][0]['fmt'] == {'len': 8, 'max': 255, 'unit': 'hex'}
            continue
        if key == '6F1|12|22586F':
            assert width == 1 and layout == [(0, 16)]
            assert c['signals'][0]['id'] == '4SERIES_EOP'
            assert c['signals'][0]['fmt'] == {'len': 16, 'max': 65535, 'unit': 'scalar'}
            continue
        for i, signal in enumerate(c['signals']):
            assert signal['id'] == f"4SERIES_RESEARCH_{c['eax']}_{key[-4:]}_BYTE{i+1}"
            assert signal['fmt']['len'] == 8 and signal['fmt'].get('bix', 0) == i*8
        if key == '6F1|12|22402B':
            assert width == 6 and layout == [(0, 16), (16, 16), (32, 16)]
        elif key == '6F1|30|22DB99':
            assert width == 3 and layout == [(0, 16)]
        elif key == '6F1|12|224002':
            assert width == 1 and layout == [(i, 1) for i in (0, 3, 4, 5, 6, 7)]
        elif key == '6F1|56|22DCDD':
            assert width == 12 and layout == [(i*8, 8) for i in range(8)]
        else:
            assert layout == [(0, 8*width)]
    assert not views
    check_overlapping_signals(json.dumps(raw))
    check_overlapping_signals(json.dumps({'commands': decoded}))

    with open(signalset_path) as f:
        assert f.read() == formatted

if __name__ == '__main__':
    # Use pytest's main function with xdist arguments
    pytest.main([__file__, '-xvs', '-n', 'auto'])
