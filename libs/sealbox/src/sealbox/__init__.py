"""sealbox: envelope encryption for an app's local data.

* :mod:`sealbox.seal` - :func:`~sealbox.seal.seal` and
  :func:`~sealbox.seal.unseal` (AES-256-GCM, bound to a context) in an app's own
  :class:`~sealbox.seal.Format`; a :class:`~sealbox.seal.Sealer` holding a data
  key; HKDF key derivation.
* :mod:`sealbox.keys` - a :class:`~sealbox.keys.KeyFile`: a data key sealed under a
  password (scrypt) and under a recovery code (HKDF), and the codes themselves.
"""
