"""CAPY Multi-Agent Framework — domain-neutral autonomous agent runtime.

Successor to the v2.x ``phantom-testnet-grinder`` package. The runtime no
longer assumes a single vertical: any operator-supplied target profile
(browser-driven game, points campaign, governance, DEX volume, NFT
marketplace, infra workload, identity programme, mobile app, etc.) is
expressed in ``config/config.yaml.target_template`` and consumed by the
canonical agents (Worker / Strategist / Curator / Communicator / Watcher /
Researcher).
"""

__version__ = "3.0.0"
