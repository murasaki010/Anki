"""Read WordNet 3.0 derivational links (+) for related-word mnemonics."""
import collections
import zipfile


def families(path, words):
    inventory = {}
    links = collections.defaultdict(set)
    with zipfile.ZipFile(path) as z:
        for part in ['noun','verb','adj','adv']:
            for line in z.open('wordnet/data.' + part):
                if not line[:1].isdigit():
                    continue
                cols = line.decode().split('|',1)[0].split()
                count = int(cols[3],16)
                end = 4 + 2*count
                lemmas = cols[4:end:2]
                inventory[cols[0], 'r' if part == 'adv' else part[0]] = lemmas
                if not words.intersection(lemmas):
                    continue
                for i in range(end+1, end+1+4*int(cols[end]), 4):
                    op,offset,pos,indices = cols[i:i+4]
                    if op != '+':
                        continue
                    source = lemmas[int(indices[:2],16)-1]
                    links[source].add((offset,pos,int(indices[2:],16)-1))
    result = {}
    for w in words:
        related = []
        for offset,pos,idx in links[w]:
            other = inventory[offset,pos][idx]
            if w == other or not other.isalpha() or other[:3] != w[:3] or not other.islower():
                continue
            related.append(other)
        if related:
            result[w] = min(related,key=lambda x:(x not in words,len(x),x))
    return result
