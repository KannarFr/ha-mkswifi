"""DataUpdateCoordinator for MKS WIFI."""

from datetime import timedelta
from typing import override

from mkswifi import MksWifiClient, MksWifiError, PrinterState, PrinterStatus

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DOMAIN,
    LOGGER,
    CONF_SCAN_INTERVAL_IDLE,
    CONF_SCAN_INTERVAL_PRINTING,
    CONF_SCAN_INTERVAL_OFFLINE,
    DEFAULT_SCAN_INTERVAL_IDLE,
    DEFAULT_SCAN_INTERVAL_PRINTING,
    DEFAULT_SCAN_INTERVAL_OFFLINE,
)

type MksWifiConfigEntry = ConfigEntry[MksWifiDataUpdateCoordinator]


class MksWifiDataUpdateCoordinator(DataUpdateCoordinator[PrinterStatus]):
    """Poll the printer status."""

    config_entry: MksWifiConfigEntry
    firmware: str | None = None

    def __init__(self, hass: HomeAssistant, entry: MksWifiConfigEntry) -> None:
        """Initialize the coordinator."""
        self.client = MksWifiClient(entry.data[CONF_HOST], entry.data[CONF_PORT])
        self.interval_idle = entry.options.get(
            CONF_SCAN_INTERVAL_IDLE, DEFAULT_SCAN_INTERVAL_IDLE
        )
        self.interval_printing = entry.options.get(
            CONF_SCAN_INTERVAL_PRINTING, DEFAULT_SCAN_INTERVAL_PRINTING
        )
        self.interval_offline = entry.options.get(
            CONF_SCAN_INTERVAL_OFFLINE, DEFAULT_SCAN_INTERVAL_OFFLINE
        )
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.data[CONF_HOST]}",
            update_interval=timedelta(seconds=self.interval_idle),
        )

    @override
    async def _async_setup(self) -> None:
        """Read the firmware name once, for the device info."""
        try:
            self.firmware = await self.client.get_firmware()
        except MksWifiError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="communication_error",
            ) from err

    @override
    async def _async_update_data(self) -> PrinterStatus:
        """Fetch the printer status."""
        try:
            status = await self.client.get_status()

            match status.state:
                case PrinterState.IDLE:
                    interval = self.interval_idle
                case PrinterState.PRINTING | PrinterState.PAUSED:
                    interval = self.interval_printing
                case _:
                    interval = self.interval_offline

            self.update_interval = timedelta(seconds=interval)
            return status
        except MksWifiError as err:
            self.update_interval = timedelta(seconds=self.interval_offline)
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="communication_error",
            ) from err
