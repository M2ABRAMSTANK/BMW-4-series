import copy
import json
import glob
import os
import pytest
from pathlib import Path

# These will be imported from the schemas repository
from schemas.python.json_formatter import format_file
from schemas.python.overlapping_signals import check_overlapping_signals
from schemas.python.signals_testing import find_test_yaml_files, register_test_classes


# Confirmed engineering values may overlap the same request's retained raw bytes.
# Each entry records the logical ECU, DID, bit offset, and field width.
REVIEWED_RAW_OVERLAPS = {
    '4SERIES_402B_IBS_TEMPERATURE': ('12', '402B', 0, 16),
    '4SERIES_402B_IBS_VOLTAGE': ('12', '402B', 16, 16),
    '4SERIES_402B_IBS_CURRENT': ('12', '402B', 32, 16),
    '4SERIES_4202_ACCEPTED': ('12', '4202', 0, 16),
    '4SERIES_4203_ACCEPTED': ('12', '4203', 0, 16),
    '4SERIES_4206_ACCEPTED': ('12', '4206', 0, 16),
    '4SERIES_4402_ACCEPTED': ('12', '4402', 0, 16),
    '4SERIES_4600_ACCEPTED': ('12', '4600', 0, 16),
    '4SERIES_4601_ACCEPTED': ('12', '4601', 0, 16),
    '4SERIES_4606_BATTERY_CURRENT': ('12', '4606', 0, 16),
    '4SERIES_460C_DME_MODULE_VOLTAGE': ('12', '460C', 0, 16),
    '4SERIES_460E_STARTING_MARGIN': ('12', '460E', 0, 16),
    '4SERIES_4617_GENERATOR_TORQUE': ('12', '4617', 0, 16),
    '4SERIES_4650_ACCEPTED': ('12', '4650', 0, 8),
    '4SERIES_4704_LAMBDA_TARGET': ('12', '4704', 0, 16),
    '4SERIES_480B_ACCEPTED': ('12', '480B', 0, 16),
    '4SERIES_4811_LONGITUDINAL_ACCELERATION': ('12', '4811', 0, 8),
    '4SERIES_4ACC_ACCEPTED': ('12', '4ACC', 0, 16),
    '4SERIES_4ACD_ACCEPTED': ('12', '4ACD', 0, 16),
    '4SERIES_4AD2_ACCEPTED': ('12', '4AD2', 0, 8),
    '4SERIES_4AD3_ACCEPTED': ('12', '4AD3', 0, 8),
    '4SERIES_4AEC_THERMAL_BAND_SHARE': ('12', '4AEC', 0, 16),
    '4SERIES_4AF6_THERMAL_BAND_SHARE': ('12', '4AF6', 0, 16),
    '4SERIES_573C_ACCEPTED': ('12', '573C', 0, 16),
    '4SERIES_57A1_ACCEPTED': ('12', '57A1', 0, 16),
    '4SERIES_57AD_ACCEPTED': ('12', '57AD', 0, 16),
    '4SERIES_57B5_GENERATOR_SPEED': ('12', '57B5', 0, 16),
    '4SERIES_57D2_ACCEPTED': ('12', '57D2', 0, 16),
    '4SERIES_5804_ACCEPTED': ('12', '5804', 0, 8),
    '4SERIES_580B_ACCEPTED': ('12', '580B', 0, 16),
    '4SERIES_5812_ACCEPTED': ('12', '5812', 0, 16),
    '4SERIES_5814_ACCEPTED': ('12', '5814', 0, 16),
    '4SERIES_5818_ACCEPTED': ('12', '5818', 0, 8),
    '4SERIES_5826_ACCEPTED': ('12', '5826', 0, 16),
    '4SERIES_583C_BATTERY_ADC_VOLTAGE': ('12', '583C', 0, 8),
    '4SERIES_583F_THROTTLE_TARGET': ('12', '583F', 0, 8),
    '4SERIES_584A_ELECTRIC_MACHINE_STATUS': ('12', '584A', 0, 16),
    '4SERIES_5852_BATTERY_CURRENT': ('12', '5852', 0, 16),
    '4SERIES_586F_OIL_PRESSURE': ('12', '586F', 0, 16),
    '4SERIES_5882_START_THERMAL_REFERENCE': ('12', '5882', 0, 16),
    '4SERIES_5896_MODELED_AFTER_CATALYST_TEMP': ('12', '5896', 0, 16),
    '4SERIES_58D1_SHUTDOWN_THERMAL_REFERENCE': ('12', '58D1', 0, 16),
    '4SERIES_58F3_ACCEPTED': ('12', '58F3', 0, 16),
    '4SERIES_5949_FUEL_TANK_LEFT': ('12', '5949', 0, 8),
    '4SERIES_594A_FUEL_TANK_RIGHT': ('12', '594A', 0, 8),
    '4SERIES_5956_ACCEPTED': ('12', '5956', 0, 16),
    '4SERIES_597F_BATTERY_CURRENT': ('12', '597F', 0, 16),
    '4SERIES_59D4_AIR_PRE_THROTTLE_TEMP': ('12', '59D4', 0, 16),
    '4SERIES_59EB_VEHICLE_SPEED': ('12', '59EB', 0, 16),
    '4SERIES_F150_DIAGNOSTIC_DESCRIPTION_INDEX': ('12', 'F150', 0, 24),
    '4SERIES_DB99_STEERING_TORQUE': ('30', 'DB99', 0, 16),
}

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

    # TG references intentionally decode the same bytes in multiple folders.
    # Permit only the exact same-command aliases in the public test mapping;
    # continue checking all original signals for unintended overlaps.
    formatted, _ = format_file(signalset_path, return_overlaps=True)
    data = json.loads(formatted)
    mapping = json.loads((REPO_ROOT / 'tests/tg_reference_aliases.json').read_text())
    expected = {alias: (entry['source'], entry['path']) for alias, entry in mapping.items()}
    seen = set()
    seen_overlaps = set()
    original = copy.deepcopy(data)
    for command in original['commands']:
        sources = {s['id']: s for s in command['signals'] if s['id'] not in expected}
        retained = []
        for signal in command['signals']:
            if signal['id'] in expected:
                source_id, path = expected[signal['id']]
                source = sources[source_id]  # Must share the same request.
                assert signal['fmt'] == source['fmt']
                assert signal['path'] == path
                assert not signal.get('hidden', False)
                assert signal['id'] not in seen
                seen.add(signal['id'])
            else:
                assert not signal['id'].startswith('BMW_TEST_REF_')
                retained.append(signal)
        disjoint = []
        for signal in retained:
            identifier = signal['id']
            if identifier not in REVIEWED_RAW_OVERLAPS:
                disjoint.append(signal)
                continue
            ecu, did, start, width = REVIEWED_RAW_OVERLAPS[identifier]
            assert command['hdr'] == '6F1'
            assert command['eax'] == ecu
            assert command['rax'] == '6' + ecu
            assert command['cmd'] == {'22': did}
            assert command.get('filter') == {'years': [2019]}
            assert (signal['fmt'].get('bix', 0), signal['fmt']['len']) == (start, width)
            assert identifier not in seen_overlaps
            seen_overlaps.add(identifier)
            raw_prefix = f'4SERIES_RESEARCH_{ecu}_{did}_BYTE'
            shared_fields = []
            for other in retained:
                if other is signal:
                    continue
                other_start = other['fmt'].get('bix', 0)
                other_end = other_start + other['fmt']['len']
                if other_start < start + width and start < other_end:
                    shared_fields.append(other['id'])
            expected_raw = ('4SERIES_EOP',) if did == '586F' else tuple(
                f'{raw_prefix}{byte + 1}' for byte in range(start // 8, (start + width) // 8)
            )
            assert set(shared_fields) == set(expected_raw)
        command['signals'] = disjoint
    if test_file == 'default.json':
        assert seen == set(expected)
        assert seen_overlaps == set(REVIEWED_RAW_OVERLAPS)
    check_overlapping_signals(json.dumps(original))

    with open(signalset_path) as f:
        assert f.read() == formatted

if __name__ == '__main__':
    # Use pytest's main function with xdist arguments
    pytest.main([__file__, '-xvs', '-n', 'auto'])
