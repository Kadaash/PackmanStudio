from setuptools import setup, find_packages
import os
from packmanlib import about

description = "Tool for VOS packaging"

setup(
    name='vfi-packman',
    version=about.__version__ + '+' + os.environ.get('BUILD_NUMBER', 'dev0'),
    license='Copyright Verifone, Inc. All rights reserved.',
    description=description,
    long_description=description,
    long_description_content_type="text/markdown",
    platforms=['Linux', 'Windows'],
    url='https://bitbucket.verifone.com:8443/projects/IFADK/repos/tools-packman',
    packages=find_packages(include=['packmanlib*', 'packmanweb*', 'packmancli*'], exclude=['*test*', 'test.*']),
    include_package_data=True, # use files defined in MANIFEST.in
    scripts=['packman.py'],
    entry_points={
        'console_scripts': [
            'packman=packman:main',
        ],
    },
    python_requires='>=3.8.0',
    install_requires=[
        'jsonschema>=3.2.0',
        'pyelftools>=0.27',
        'greenery>=4.1.0',
        'asn1crypto>=1.4.0',
        'numpy>=1.21.5',
        'bsdiff4>=1.2.4'
    ],
    extras_require={
        "ui": [
            'Flask>=2.0.2',
            'Werkzeug>=2.0.2',
        ],
    },
)
