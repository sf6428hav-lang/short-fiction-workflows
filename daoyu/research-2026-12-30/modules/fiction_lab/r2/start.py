"""Explicit Python entry points. Never accepts a credential and never creates a provider."""
from pathlib import Path
from . import example, check
from .study import get, freeze, shuffle
from .controls import cross

def prepare_pair(materials,private_folder):
    src=get(materials)
    folder=Path(private_folder)
    check(not folder.exists(),'请用独立批次')
    order=shuffle(['old','new'])
    return [freeze(folder/topic,src['fresh'][topic],src['common'],order[::sign],
                   src['languages'][topic]) for sign,topic in [(1,'F1'),(-1,'F2')]]

def external_task(materials,topic):
    """Public input to both workflow operators. Excludes group labels, review rule and other topics."""
    s=get(materials)
    return dict(project=s['fresh'][topic],model_settings=s['common'])

def transfer(materials,private_folder,topic,writer):
    s=get(materials)
    d=s['transfer'][topic]
    return cross(Path(private_folder)/topic,writer,s['common'],d['groups'],d['source'],example('lead','近身'))
