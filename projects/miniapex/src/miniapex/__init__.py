# Path: APEX/MiniAPEX/src/miniapex/__init__.py
# Used by: MiniAPEX run/trainer/gui, discovery_growth.py consumers
# Uses:    all submodules listed below
#
# MiniAPEX: two-level convergence loop + adaptive front/discovery.
#
# Capabilities are loaded on demand. Importing an independent component such
# as miniapex.front must not require every optional model backend (notably
# UHE), otherwise prototype tests cannot isolate the part they are proving.

__all__ = [
    # model
    "ApexSystem", "ApexLoop", "ConceptLoop", "ActionLoop", "ActivationPair",
    "pair_signal", "build_holo_apex", "build_tori_apex",
    # front
    "InputProbe", "ContextProbe", "InputRouter", "DiscoveryFront",
    # concept module interface
    "ConceptModule",
    # blocks
    "make_block", "popup_block",
    # pair records
    "PairBank", "PairCandidate", "make_tag",
    # lifecycle
    "TokenLifecycle", "LifecycleDecision",
    # training pressure
    "ActiveTrainingPressure", "ItemPressure",
    # discovery growth (bridges lifecycle → model)
    "DiscoveryGrowth", "GrowthRecord",
    # active sampling
    "ActiveSampler",
    # self-training
    "SelfTrainer",
]

_EXPORT_MODULES = {
    # model
    "ApexSystem": "miniapex.model",
    "ApexLoop": "miniapex.model",
    "ConceptLoop": "miniapex.model",
    "ActionLoop": "miniapex.model",
    "ActivationPair": "miniapex.model",
    "pair_signal": "miniapex.model",
    "build_holo_apex": "miniapex.model",
    "build_tori_apex": "miniapex.model",
    # front
    "InputProbe": "miniapex.front",
    "ContextProbe": "miniapex.front",
    "InputRouter": "miniapex.front",
    "DiscoveryFront": "miniapex.front",
    # remaining modular surfaces
    "ConceptModule": "miniapex.concept_module",
    "make_block": "miniapex.blocks",
    "popup_block": "miniapex.blocks",
    "PairBank": "miniapex.pair_bank",
    "PairCandidate": "miniapex.pair_bank",
    "make_tag": "miniapex.pair_bank",
    "TokenLifecycle": "miniapex.lifecycle",
    "LifecycleDecision": "miniapex.lifecycle",
    "ActiveTrainingPressure": "miniapex.training_pressure",
    "ItemPressure": "miniapex.training_pressure",
    "DiscoveryGrowth": "miniapex.discovery_growth",
    "GrowthRecord": "miniapex.discovery_growth",
    "ActiveSampler": "miniapex.active_sampler",
    "SelfTrainer": "miniapex.self_trainer",
}


def __getattr__(name: str):
    module_name = _EXPORT_MODULES.get(name)
    if module_name is None:
        raise AttributeError(f"module 'miniapex' has no attribute {name!r}")
    from importlib import import_module

    value = getattr(import_module(module_name), name)
    globals()[name] = value
    return value
