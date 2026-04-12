from setuptools import setup, find_packages

setup(
    name="network-brain",
    version="0.1.0",
    description="Local AI that learns your network topology, devices, and usage patterns",
    author="Network Brain",
    packages=find_packages(),
    install_requires=[
        "requests>=2.31.0",
        "rich>=13.7.0",
        "pyyaml>=6.0.1",
        "pydantic>=2.5.0",
        "asyncpg>=0.29.0",
        "fastapi>=0.109.0",
        "uvicorn>=0.27.0",
        "jinja2>=3.1.3",
    ],
    extras_require={
        "llm": ["ollama>=0.3.0"],
        "dev": ["pytest>=8.0.0", "pytest-asyncio>=0.23.0"],
    },
    entry_points={
        "console_scripts": [
            "network-brain=network_brain.src.__main__:main",
        ],
    },
    python_requires=">=3.10",
)
