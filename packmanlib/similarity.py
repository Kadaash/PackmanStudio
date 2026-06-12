import hashlib
import itertools
import numpy as np


def iter_middle_out(a, start):
    # iterate from 'start' alternating before and after
    for i, j in itertools.zip_longest(a[start:], reversed(a[:start])):
        if i is not None:
            yield i
        if j is not None:
            yield j

class SimEntry:
    def __init__( self, cid, content_from_cid, size_from_cid ):
        self.cid = cid
        self.size = size_from_cid(self.cid)
        self.content_from_cid = content_from_cid
        self.computed = False
        self.unigram_fp = None
        self.bigram_fp = None
        self.digest = None
    
    def __hash__(self):
        return hash(self.cid)

    def __eq__(self, other):
        return self.cid == other.cid

    def __compute(self):
        if not self.computed:
            a_u8 = np.frombuffer(self.content_from_cid(self.cid), dtype=np.uint8)
            # compute digest
            self.digest = hashlib.sha512(a_u8.tobytes()).digest()
            # compute bigram fingerprint
            if a_u8.size & 1:
                # make even (ignore last byte if odd size)
                a_u8 = a_u8[:-1]
            a_u16 = a_u8.view(np.uint16)
            # avoid negative dimension
            size = max(a_u8.size-1, 0)
            bigram = np.lib.stride_tricks.as_strided( a_u16, shape=(size,), strides=(1,) )
            self.bigram_fp = np.bincount(bigram, minlength=65536)
            # compute unigram fingerprint
            self.unigram_fp = np.sum( self.bigram_fp.reshape(-1, 256), axis=1 )
            self.computed = True

    @staticmethod
    def __jaccard_similarity(fp1, fp2):
        # compute Jaccard distance
        union = np.sum( np.maximum(fp1, fp2) )
        inter = np.sum( np.minimum(fp1, fp2) )
        return inter / union

    def __unigram_similarity(self, other):
        return SimEntry.__jaccard_similarity(self.unigram_fp, other.unigram_fp)

    def __bigram_similarity(self, other):
        return SimEntry.__jaccard_similarity(self.bigram_fp, other.bigram_fp)

    def __size_similar_to(self, other, min_similarity):
        s1 = self.size
        s2 = other.size
        if s1 == 0 and s2 == 0:
            return 1.0
        sim = min(s1, s2) / max(s1, s2)
        return sim >= min_similarity

    def __similar_to(self, other, min_similarity ):
        self.__compute()
        other.__compute()
        # digest equal
        if self.__equal_to(other):
            return True, 1.0
        # unigram similarity (upper bound vs bigram) for faster discard
        unigram_sim = self.__unigram_similarity(other)
        if unigram_sim < min_similarity:
            return False, unigram_sim
        # bigram similarity
        bigram_sim = self.__bigram_similarity(other)
        if bigram_sim < min_similarity:
            return False, bigram_sim
        return True, bigram_sim

    def __equal_to(self, other ):
        self.__compute()
        other.__compute()
        return self.digest == other.digest
    
    def __clear(self):
        self.computed = False
        self.unigram_fp = None
        self.bigram_fp = None
        self.digest = None

    @staticmethod
    def find_similar(src_entries, dst_entries, min_size, min_similarity):
        # sort entries by size
        src_entries.sort( key=lambda x: x.size )
        dst_entries.sort( key=lambda x: x.size )
        # keep only the best similarity for each dst entry
        best_similar = {}
        # source search window
        src_start = 0
        src_end = 0
        src_start_equal = 0

        for dst in dst_entries:
            # discard if too small
            if dst.size < min_size:
                continue
            # adjust source window start
            while ( src_start < len(src_entries) and 
                    src_entries[src_start].size < dst.size and 
                    not dst.__size_similar_to(src_entries[src_start], min_similarity) ):
                src_entries[src_start].__clear()
                src_start += 1
            # adjust source window end
            src_end = max(src_end, src_start)
            while src_end < len(src_entries) and dst.__size_similar_to(src_entries[src_end], min_similarity):
                src_end += 1
            # find start of equal range
            while src_start_equal < src_end and src_entries[src_start_equal].size < dst.size:
                src_start_equal += 1
            # find end of equal range
            src_end_equal = src_start_equal
            while src_end_equal < src_end and src_entries[src_end_equal].size == dst.size:
                src_end_equal += 1
            # compute middle of equal sizes
            middle_equal = (src_start_equal + src_end_equal) >> 1
            # check window middle out for candidates (ie equal/similar sizes first)
            best_similarity_found = min_similarity
            for src in iter_middle_out(src_entries[src_start:src_end], middle_equal - src_start):
                # if searching on itself, avoid comparing entry with itself and avoid duplicates
                if src_entries == dst_entries and (src == dst or src in best_similar):
                    continue
                found, sim = dst.__similar_to( src, best_similarity_found )
                if found:
                    best_similarity_found = sim
                    content_equal = dst.__equal_to(src)
                    best_similar[dst] = { 'sim': sim, "equal": content_equal, "src": src.cid, "dst": dst.cid }
                    if content_equal:
                        break
            dst.__clear()
        similar = list(best_similar.values())
        similar.sort( key=lambda x: x['sim'], reverse=True )
        return similar
