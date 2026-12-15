"""A hand-picked list of good starter models, in plain language.

Any other model from https://ollama.com/library can still be downloaded by typing its name.
Sizes are approximate download sizes in GB.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogModel:
    name: str
    title: str
    size_gb: float
    blurb: str
    tags: tuple = ()


CATALOG = [
    CatalogModel("qwen3:0.6b", "Qwen 3 Tiny", 0.5, "Very small and fast. Runs on almost any computer.", ("tiny",)),
    CatalogModel("gemma3:1b", "Gemma 3 Small", 0.8, "Google's small model. Quick answers on older laptops.", ("tiny",)),
    CatalogModel("llama3.2:3b", "Llama 3.2", 2.0, "Meta's friendly all-rounder. A great first model.", ("recommended",)),
    CatalogModel("granite4:3b", "Granite 4 Small", 2.1, "IBM's compact model, good at following instructions.", ()),
    CatalogModel("qwen3:4b", "Qwen 3", 2.5, "Smart for its size and can 'think' before it answers.", ("recommended", "thinking")),
    CatalogModel("phi4-mini", "Phi-4 Mini", 2.5, "Microsoft's small model, good at maths and logic.", ()),
    CatalogModel("gemma3:4b", "Gemma 3", 3.4, "Google's model. Can also look at pictures.", ("vision",)),
    CatalogModel("mistral:7b", "Mistral 7B", 4.4, "A classic, reliable general model.", ()),
    CatalogModel("qwen2.5-coder:7b", "Qwen 2.5 Coder", 4.7, "Helps you write and fix code.", ("code",)),
    CatalogModel("qwen3:8b", "Qwen 3 Medium", 5.2, "Strong reasoning. Needs about 8 GB of memory.", ("thinking",)),
    CatalogModel("deepseek-r1:8b", "DeepSeek R1", 5.2, "Thinks step by step through hard problems.", ("thinking",)),
    CatalogModel("qwen3-vl:8b", "Qwen 3 Vision", 6.2, "Understands images as well as text.", ("vision",)),
    CatalogModel("gemma3:12b", "Gemma 3 Large", 8.2, "Higher quality answers. Best with a graphics card.", ("vision",)),
    CatalogModel("qwen3:14b", "Qwen 3 Large", 9.3, "High quality. Best with 16 GB of memory or a graphics card.", ("thinking",)),
    CatalogModel("gpt-oss:20b", "GPT-OSS 20B", 14.0, "OpenAI's open model. Needs a powerful computer.", ("thinking",)),
    CatalogModel("gemma3:27b", "Gemma 3 XL", 17.0, "Top quality. Needs a high-end graphics card.", ("vision",)),
]
