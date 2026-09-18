from setuptools import setup, find_packages

setup(
    name="thuwhatbird",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "openai>=1.0.0",
        "rich>=13.0",
    ],
    entry_points={
        "console_scripts": [
            "thuwhatbird=thuwhatbird.main:main",
        ],
    },
)
