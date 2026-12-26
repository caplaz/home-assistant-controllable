# Changelog

## 1.1.0 - 2026-12-15

### Added

- Setup asks which entity to control when the chosen device has more than one switch, light, or fan (#2)
- Options flow (Configure button) to change the controlled entity later; the entry reloads on save

### Fixed

- Without an explicit choice, the device's primary entity is now picked instead of the first one in registry order, so config entities such as a TP-Link auto-update or LED switch are no longer chosen over the light (#2). Existing entries pick up the new default on update.
- `is_synced` now follows external changes to the target entity; previously it was only recomputed when the virtual switch itself was toggled
- `is_synced` is no longer reported as `true` at startup before the target has a state; an `unavailable`/`unknown` target counts as not synced
- A controllable no longer considers its own (or another controllable's) switch as a target candidate
- Removed a global `state_changed` listener that never matched and was never unsubscribed on unload
- Setup form labels and the `invalid_device` error message were missing from the translations

## 1.0.1 - 2025-12-22

### Fixed

- KeyError: 'target_entity' when handling state changes for config entries missing the target_entity key

## 1.0.0 - 2025-12-17

### Added

- Initial release of Controllable integration
- Virtual switch entities that proxy real Home Assistant entities
- Synchronization tracking to prevent automation overrides
- UI configuration flow with entity selector
- Support for switch, light, and fan entities
- Entities added to target's device registry
- Event-driven sync updates
- Diagnostics and logging support
- Bronze quality scale compliance

### Features

- `is_synced` attribute indicates state synchronization
- `target_entity` attribute shows proxied entity
- Automatic sync restoration when states match
