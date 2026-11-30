from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class CapabilityManifest:
    id: str
    version: str
    media_types: tuple[str, ...] = ()
    mime_patterns: tuple[str, ...] = ()
    operations: tuple[str, ...] = ()
    required_permissions: tuple[str, ...] = ()
    required_services: tuple[str, ...] = ()
    available: bool = True

    def public(self):
        return {
            'id': self.id,
            'version': self.version,
            'media_types': list(self.media_types),
            'mime_patterns': list(self.mime_patterns),
            'operations': list(self.operations),
            'required_permissions': list(self.required_permissions),
            'available': self.available,
        }


class CapabilityError(Exception):
    pass


class CapabilityRegistry:
    def __init__(self):
        self._manifests: dict[str, CapabilityManifest] = {}
        self._implementations: dict[str, Any] = {}

    def register(self, manifest, implementation=None):
        if manifest.id in self._manifests:
            raise CapabilityError(f'duplicate capability: {manifest.id}')
        self._manifests[manifest.id] = manifest
        if implementation is not None:
            self._implementations[manifest.id] = implementation

    def get(self, capability_id):
        return self._manifests.get(capability_id)

    def implementation(self, capability_id):
        return self._implementations.get(capability_id)

    def require(self, capability_id):
        manifest = self.get(capability_id)
        implementation = self.implementation(capability_id)
        if manifest is None or implementation is None or not manifest.available:
            raise CapabilityError(f'capability unavailable: {capability_id}')
        return implementation

    def all(self):
        return [self._manifests[key] for key in sorted(self._manifests)]

    def for_operation(self, operation):
        return [
            manifest
            for manifest in self.all()
            if operation in manifest.operations and manifest.available
        ]

    def for_media_type(self, media_type, operation=None):
        matches = []
        for manifest in self.all():
            if media_type not in manifest.media_types or not manifest.available:
                continue
            if operation is None or operation in manifest.operations:
                matches.append(manifest)
        return matches

    def resolve_media_type(self, media_type, operation=None):
        matches = self.for_media_type(media_type, operation)
        if len(matches) != 1:
            raise CapabilityError(
                f'ambiguous capability for {media_type}:{[m.id for m in matches]}'
            )
        return self.require(matches[0].id)

    def discovery(self):
        return [manifest.public() for manifest in self.all()]
