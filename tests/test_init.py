"""Tests for the MKS WIFI integration setup."""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import MagicMock

from mkswifi import MksWifiConnectionError, PrinterState
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.mks_wifi.const import (
    CONF_SCAN_INTERVAL_IDLE,
    CONF_SCAN_INTERVAL_OFFLINE,
    CONF_SCAN_INTERVAL_PRINTING,
    DEFAULT_SCAN_INTERVAL_IDLE,
    DEFAULT_SCAN_INTERVAL_OFFLINE,
    DEFAULT_SCAN_INTERVAL_PRINTING,
    DOMAIN,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .conftest import HOST, STATUS


async def test_load_unload_entry(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Test loading and unloading the config entry."""
    assert init_integration.state is ConfigEntryState.LOADED

    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, init_integration.entry_id), init_integration.entry_id
    )
    assert device is not None
    assert device.manufacturer == "Makerbase"
    assert device.model == "MKS WIFI"
    assert device.name == f"MKS WIFI {HOST}"
    assert device.sw_version == "TFT24"
    assert device.configuration_url == f"http://{HOST}/"

    await hass.config_entries.async_unload(init_integration.entry_id)
    await hass.async_block_till_done()
    assert init_integration.state is ConfigEntryState.NOT_LOADED


@pytest.mark.parametrize("method", ["get_status", "get_firmware"])
async def test_setup_retry(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_mkswifi_client: MagicMock,
    method: str,
) -> None:
    """Test the entry is retried when the printer cannot be reached."""
    getattr(mock_mkswifi_client, method).side_effect = MksWifiConnectionError
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY

@pytest.mark.usefixtures("init_integration")
@pytest.mark.parametrize(
    ("state", "expected_interval"),
    [
        (PrinterState.IDLE, DEFAULT_SCAN_INTERVAL_IDLE),
        (PrinterState.PRINTING, DEFAULT_SCAN_INTERVAL_PRINTING),
        (PrinterState.PAUSED, DEFAULT_SCAN_INTERVAL_PRINTING),
        (PrinterState.UNKNOWN, DEFAULT_SCAN_INTERVAL_OFFLINE),
    ],
)
async def test_polling_interval_by_state(
    init_integration: MockConfigEntry,
    mock_mkswifi_client: MagicMock,
    state: PrinterState,
    expected_interval: int,
) -> None:
    """Test the polling interval depends on the printer state."""
    coordinator = init_integration.runtime_data

    mock_mkswifi_client.get_status.return_value = replace(
        STATUS, state=state
    )

    await coordinator.async_refresh()

    assert coordinator.update_interval == timedelta(
        seconds=expected_interval
    )

@pytest.mark.usefixtures("init_integration")
async def test_polling_interval_offline_and_recovery(
    init_integration: MockConfigEntry,
    mock_mkswifi_client: MagicMock,
) -> None:
    """Test the polling interval changes offline and recovers."""
    coordinator = init_integration.runtime_data

    mock_mkswifi_client.get_status.side_effect = MksWifiConnectionError

    await coordinator.async_refresh()

    assert coordinator.update_interval == timedelta(
        seconds=DEFAULT_SCAN_INTERVAL_OFFLINE
    )

    mock_mkswifi_client.get_status.side_effect = None
    mock_mkswifi_client.get_status.return_value = replace(
        STATUS, state=PrinterState.IDLE
    )

    await coordinator.async_refresh()

    assert coordinator.update_interval == timedelta(
        seconds=DEFAULT_SCAN_INTERVAL_IDLE
    )

    mock_mkswifi_client.get_status.return_value = replace(
        STATUS, state=PrinterState.PRINTING
    )

    await coordinator.async_refresh()

    assert coordinator.update_interval == timedelta(
        seconds=DEFAULT_SCAN_INTERVAL_PRINTING
    )

async def test_custom_polling_intervals(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_mkswifi_client: MagicMock,
) -> None:
    """Test custom polling intervals are used."""
    options = {
        CONF_SCAN_INTERVAL_IDLE: 90,
        CONF_SCAN_INTERVAL_PRINTING: 15,
        CONF_SCAN_INTERVAL_OFFLINE: 180,
    }

    mock_config_entry.add_to_hass(hass)

    hass.config_entries.async_update_entry(
        mock_config_entry, options=options
    )

    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    coordinator = mock_config_entry.runtime_data

    for state, expected in (
        (PrinterState.IDLE, 90),
        (PrinterState.PRINTING, 15),
        (PrinterState.PAUSED, 15),
        (PrinterState.UNKNOWN, 180),
    ):
        mock_mkswifi_client.get_status.return_value = replace(
            STATUS, state=state
        )

        await coordinator.async_refresh()

        assert coordinator.update_interval == timedelta(seconds=expected)

    mock_mkswifi_client.get_status.side_effect = MksWifiConnectionError

    await coordinator.async_refresh()

    assert coordinator.update_interval == timedelta(seconds=180)

@pytest.mark.usefixtures("init_integration")
async def test_reload_on_options_change(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test the integration reloads when polling options change."""
    old_coordinator = mock_config_entry.runtime_data

    hass.config_entries.async_update_entry(
        mock_config_entry,
        options={
            CONF_SCAN_INTERVAL_IDLE: 90,
            CONF_SCAN_INTERVAL_PRINTING: 15,
            CONF_SCAN_INTERVAL_OFFLINE: 180,
        },
    )

    await hass.async_block_till_done()

    new_coordinator = mock_config_entry.runtime_data

    assert new_coordinator is not old_coordinator
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert new_coordinator.update_interval == timedelta(seconds=15)