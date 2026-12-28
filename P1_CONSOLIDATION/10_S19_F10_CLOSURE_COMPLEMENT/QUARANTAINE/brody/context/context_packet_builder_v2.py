"""brody/context/context_packet_builder_v2.py — Re-export shim.

memory_retrieval_bridge imports ContextPacketV2 from this module name.
The canonical implementation lives in context_packet_v2.py.
"""
from brody.context.context_packet_v2 import ContextPacketV2  # noqa: F401

__all__ = ["ContextPacketV2"]
