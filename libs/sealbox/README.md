# sealbox

Envelope encryption for an app's local data (needs `cryptography`).

Each owner gets a random 256-bit data key. A `KeyFile` keeps it sealed twice: under the password (scrypt) and under a printable recovery code (HKDF). Changing the password re-seals the key only. Data is sealed with AES-256-GCM, bound to a context so blobs can't be swapped between owners or roles.

Pick a `Format` for your app once and never change it:

```python
from sealbox.keys import KeyFile, ScryptCost, data_context
from sealbox.seal import Format, Sealer

MINE = Format(name="My App", magic=b"MYA\x01", recovery_info=b"my app recovery key v1")
keys, data_key, code = KeyFile.create("profile-1", "a long password", ScryptCost(), MINE)
sealer = Sealer(data_key, data_context("profile-1"), MINE)
blob = sealer.seal(b"secret")
```

Install for development: `python -m pip install -e libs/sealbox`. Tests: `python -m pytest libs/sealbox/tests`.
