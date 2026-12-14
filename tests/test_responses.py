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
        if key not in views:
            continue
        view = views.pop(key)
        assert c['filter'] == {'years': [2019]} and c['rax'] == '612'
        c['signals'].remove(view)
        assert all(s['id'].startswith('4SERIES_RESEARCH_12_' + key[-4:] + '_BYTE') for s in c['signals'])
        assert sum(s['fmt']['len'] for s in c['signals']) == view['fmt']['len']
        decoded.append(dict(c, signals=[view]))
    assert not views
    check_overlapping_signals(json.dumps(raw))
    check_overlapping_signals(json.dumps({'commands': decoded}))

    with open(signalset_path) as f:
        assert f.read() == formatted

if __name__ == '__main__':
    # Use pytest's main function with xdist arguments
    pytest.main([__file__, '-xvs', '-n', 'auto'])
