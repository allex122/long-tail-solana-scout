#!/usr/bin/env python3
"""Solana RPC cross-check (PLANNED — NOT yet verified live).

Idea: verify a token's mint authority and freeze authority directly from
Solana chain data (getAccountInfo on the mint, parse the Mint layout)
instead of trusting one API alone.

Status 2026-12-10: NOT implemented. A live RPC check from this machine
could not be completed in the scaffold session (the outbound RPC call
needs approval first), so this module is a stub. Until it is verified,
the Scout relies on CoinGecko token_info (Analyst key) for mint/freeze
authority, and keyless memos say those signals were not checked.

Public RPC: https://api.mainnet-beta.solana.com (no key needed).
Method: getAccountInfo with base64 encoding, then parse the 82-byte
Mint account layout: mint_authority is a COption (1 byte flag + 32 byte
pubkey) at offset 0, freeze_authority the same at offset 36.
"""

PUBLIC_RPC = "https://api.mainnet-beta.solana.com"


def mint_authorities(mint_address):
    """TODO: return (mint_authority, freeze_authority) or (None, None).

    Requires a live check of the public RPC from the machine running
    the Scout. Do not claim this works until the smoke test passes.
    """
    raise NotImplementedError(
        "Solana RPC cross-check not yet verified live — see module docstring."
    )
