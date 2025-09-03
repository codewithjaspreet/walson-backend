from setuptools import setup, find_packages

with open('requirements.txt') as f:
    install_requires = f.read().strip().split('\n')



from prosessed_order import __version__ as version

setup(
    name='prosessed_order',
    version=__version__,
    description='Custom app for processed order management',
    author='Your Name',
    author_email='your_email@example.com',
    packages=find_packages(),
    include_package_data=True,
    install_requires=install_requires,
)
