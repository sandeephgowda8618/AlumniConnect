# Changelog

All notable changes to AlumniConnect are documented here. Releases are managed with release-please from Conventional Commits merged into `main`.

## [1.2.0](https://github.com/sandeephgowda8618/AlumniConnect/compare/v1.1.0...v1.2.0) (2026-12-19)


### Features

* **frontend:** redesign every page with a shared design system ([5943480](https://github.com/sandeephgowda8618/AlumniConnect/commit/59434808f5e7339a56157cbcd87062b4bcd766ff))
* **frontend:** redesign the interface and rewrite the README ([e0027d7](https://github.com/sandeephgowda8618/AlumniConnect/commit/e0027d7c20eafe9a357a7f58389bff64b351835d))

## [1.1.0](https://github.com/sandeephgowda8618/AlumniConnect/compare/v1.0.0...v1.1.0) (2026-12-19)


### Features

* **backend:** add migrations, safe concurrency, reliable outbox and strict startup ([fb3d305](https://github.com/sandeephgowda8618/AlumniConnect/commit/fb3d305dd9ea1dc8d2c66fae4775e192882dabb7))
* complete production readiness audit, DB persistence fixes, CORS guards, and UI banner refinement ([4e41d77](https://github.com/sandeephgowda8618/AlumniConnect/commit/4e41d7787a828e8fdf88ff679320c6ff5004db93))
* production hardening ([f36431f](https://github.com/sandeephgowda8618/AlumniConnect/commit/f36431fc49777c419522d263730e5429e5caef1a))


### Bug Fixes

* **auth:** ensure navbar suppresses user pill when unauthenticated and on login/register pages ([c90a9ae](https://github.com/sandeephgowda8618/AlumniConnect/commit/c90a9ae4c005c72e1836b44da4264e0b4726411f))
* **ci:** ensure public directory exists for frontend docker build ([34a5378](https://github.com/sandeephgowda8618/AlumniConnect/commit/34a53780f5f316cead79c4a4fb13d9ebf683a54e))
* complete CI and E2E corrections ([0372fed](https://github.com/sandeephgowda8618/AlumniConnect/commit/0372fed44b1d9417209416b87f44da2b866df307))
* correct frontend quota and CI failures ([4c0a19d](https://github.com/sandeephgowda8618/AlumniConnect/commit/4c0a19db41cc5a4f4ad6928bc7b535e1f76b17e1))
* exclude setuptools from production image ([a8eb579](https://github.com/sandeephgowda8618/AlumniConnect/commit/a8eb579d655a35415c543e04d27990dbba609e2c))
* finish E2E lifecycle and image scan gates ([ec3f9e1](https://github.com/sandeephgowda8618/AlumniConnect/commit/ec3f9e136c6a44d79422eb20d0dac28ba7c37fcb))
* flatten backend runtime image layers ([8e032e8](https://github.com/sandeephgowda8618/AlumniConnect/commit/8e032e84ffc10f5c6fc38abe70c9ff5c79b7cb1c))
* **frontend:** correct time zones, role access, phone layout and error messages ([ea43a0f](https://github.com/sandeephgowda8618/AlumniConnect/commit/ea43a0feb976b6d24b39ca67a7c01b752b5dffb8))
* give the worker a health check and correct timing-dependent browser tests ([12d7bd7](https://github.com/sandeephgowda8618/AlumniConnect/commit/12d7bd7871996e3f634cd5e576fca082137937de))
* keep Bruno lifecycle requests valid YAML ([0111a69](https://github.com/sandeephgowda8618/AlumniConnect/commit/0111a69accb40a80c1d5ac950c9b0cca2f8115fa))
* purge Debian setuptools before packaging image ([07c7b94](https://github.com/sandeephgowda8618/AlumniConnect/commit/07c7b94174e5104acc35aa58df3edb439a599332))
* remove build-only setuptools from final image ([f9ef1ee](https://github.com/sandeephgowda8618/AlumniConnect/commit/f9ef1eec15858403087c281810843919616efce1))
* remove pip from backend runtime image ([a1baa76](https://github.com/sandeephgowda8618/AlumniConnect/commit/a1baa76c6c79320888dfe931f020e2b2f8c872db))
* remove setuptools metadata from runtime image ([b7e67e6](https://github.com/sandeephgowda8618/AlumniConnect/commit/b7e67e663d9c4aa80b75607a6f731424828d737e))
* remove vulnerable distro setuptools from image ([b10c79c](https://github.com/sandeephgowda8618/AlumniConnect/commit/b10c79c66f5a92fb92bd10dae0be683c85dcd82f))
* resolve E2E payloads and image scan findings ([99b1c49](https://github.com/sandeephgowda8618/AlumniConnect/commit/99b1c49da0798b9e7026d99f97d79b21e712d3ef))
* upgrade runtime setuptools for image scan ([6a71667](https://github.com/sandeephgowda8618/AlumniConnect/commit/6a716674a64720fa966a4cf07b40f495f7f47060))
* use seeded E2E catalogs and gate fixed image risks ([2b1289c](https://github.com/sandeephgowda8618/AlumniConnect/commit/2b1289cc80fd3ed39eaa850f26afd3fa318d6d8a))

## [1.0.0] - Initial release

- Initial release baseline for the AlumniConnect platform.
