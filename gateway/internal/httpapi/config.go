package httpapi

// Configuration selection (item 6.0, ADR-019, ADR-033, ADR-034, ADR-036). Handler.ConfigID stops being only a
// label and also chooses the path that serves a request. The helpers below are the ONLY place that maps a
// configuration to behaviour, and the record's labels (config_id, search_scope, cache_writes) come from the same
// helpers, so what a run did and what its log says it did cannot come from two places.
//
// The zero value is today's path. A Handler built as a struct literal has ConfigID 0, ProductBaseline false and
// WritesOff false, and then searchScope is SearchNamespace, Tier 1 is read, the query is embedded and every
// write is made: exactly what the handler did before this item. Configurations 4 and 5 take the same path;
// they differ in main.go's wiring (5 has a dependency map, an epoch source and an invalidator), not here.
//
// The paths (design.md section 3.2):
//
//	1  no cache      no Tier-1 read, no embedding, no search, no writes
//	2  Tier 1 only   Tier-1 read; no embedding, no search; a miss writes Tier 1 (and touches the LRU)
//	3  similarity    Tier-1 read; nearest entry over the whole cache; similarity >= tau
//	3' same product  Tier-1 read; nearest entry of the same product_id; similarity >= tau
//	4, 5 served rule Tier-1 read; nearest entry in the query's namespace; today's rule and arm

// SearchScope is what a request's Tier-2 search covers. Its values are interfaces.md H's search_scope.
type SearchScope string

const (
	// SearchNone: no Tier-2 search and no embedding (configurations 1 and 2).
	SearchNone SearchScope = "none"
	// SearchCache: the nearest entry over the whole cache (configuration 3).
	SearchCache SearchScope = "cache"
	// SearchProduct: the nearest entry of the request's product_id (configuration 3').
	SearchProduct SearchScope = "product"
	// SearchNamespace: the nearest entry in the query's namespace (configurations 4 and 5, and the zero value).
	SearchNamespace SearchScope = "namespace"
)

// searchScope is what the Tier-2 search covers for this handler's configuration.
func (h *Handler) searchScope() SearchScope {
	switch h.ConfigID {
	case 1, 2:
		return SearchNone
	case 3:
		if h.ProductBaseline {
			return SearchProduct
		}
		return SearchCache
	default: // 0 (a struct literal), 4 and 5
		return SearchNamespace
	}
}

// readsTier1 is false only for configuration 1, which reads nothing from the cache.
func (h *Handler) readsTier1() bool { return h.ConfigID != 1 }

// embeds is false for configurations 1 and 2: neither searches Tier 2, so the question is never embedded.
func (h *Handler) embeds() bool { return h.searchScope() != SearchNone }

// writes is false for configuration 1 and when WritesOff is set (the static arm). It gates every write to the
// cache: Put, PutTier2, touch, TrimToCapacity, BumpHitCount, the Tier-1 promotion and Register.
func (h *Handler) writes() bool { return h.ConfigID != 1 && !h.WritesOff }

// cacheWrites is the record's cache_writes: "off" when this run writes nothing to the cache.
func (h *Handler) cacheWrites() string {
	if h.writes() {
		return "on"
	}
	return "off"
}

// SearchScopeName and CacheWritesName are searchScope and cacheWrites for cmd/gateway, which prints them in its
// start line (item 6.0): main reads the labels back from the handler, so a value that never reached it shows
// there. They add no logic of their own.
func (h *Handler) SearchScopeName() string { return string(h.searchScope()) }

func (h *Handler) CacheWritesName() string { return h.cacheWrites() }
