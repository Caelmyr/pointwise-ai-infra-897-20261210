from dataclasses import asdict, dataclass
from hashlib import blake2s
from json import dumps

from ..roster import label, natural, option


def paper_id(value):
    payload = dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')
    return blake2s(payload, digest_size=18).hexdigest()


@dataclass(frozen=True, slots=True)
class Enrollment:
    season: str
    player: str
    mode: str
    hall: str
    registrar: str
    at: int
    bridge: str | None

    @classmethod
    def parse(cls, row):
        if set(row) != set(cls.__dataclass_fields__):
            raise ValueError('permit application requires player, mode, hall and evidence')
        stage = option(row['mode'], 'permit mode', ('home', 'ranked'))
        bridge = row['bridge']
        if bridge is not None:
            label(bridge, 'trial session')
            if stage == 'home':
                raise ValueError('home permit does not take a ranked challenge')
        return cls(label(row['season'], 'season'), label(row['player'], 'player'), stage,
                   label(row['hall'], 'hall'), label(row['registrar'], 'registrar'), natural(row['at'], 'permit minute'), bridge)

    def details(self):
        return asdict(self)


def code(value):
    if not isinstance(value, str) or len(value) != 36 or any(item not in '0123456789abcdef' for item in value):
        raise ValueError('invalid permit mark')
    return value
