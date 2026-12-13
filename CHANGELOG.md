# Changelog

## 1.1.0

### Added

- Hardware-accelerated OpenGL renderer.
- Native Retina rendering on compatible macOS displays.
- Expanded viewport with animated transitions.
- Reconstructed palm trees and red cone in scene_test_1.dme.
- Autonomous mesh deformation for the reference cone.
- Manual standing, resting, and free deformation controls.
- Three-axis object rotation.
- Dedicated application icons for macOS and Windows.
- Persistent user save directories in packaged builds.
- Versioned release archives and SHA-256 checksums.
- macOS disk image with an Applications shortcut.

### Changed

- Replaced the Tkinter viewport with pygame-ce, SDL2, and ModernGL.
- Reworked the interface using a 1024 × 768 logical layout.
- Revised toolbox artwork and typography.
- Improved checkerboard rendering and mesh lighting.
- Reworked simulation playback and fast-forward behavior.
- Updated the desktop build system.

### Fixed

- Geometry appearing through the checkerboard.
- Viewport borders falling behind during transitions.
- Automatic rotation of stationary objects during playback.
- Misaligned playback controls.
- Text overflowing the controls dialog.
- Low-resolution rendering on Retina displays.

## 1.0

Initial public release.

- Scene and mesh editing.
- Primitive object creation.
- Vertex manipulation.
- Observer mode.
- Paint Atlas.
- INT_MENU.
- Procedural object behavior.
- Scene and object saving.
- Native application builds.
