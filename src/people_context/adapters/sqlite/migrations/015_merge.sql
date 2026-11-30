-- Merging independently built databases. A dataset id names this database as a merge peer; it is
-- not a device id, so a bootstrapped copy (which keeps its origin's record ids) is still its own peer.
CREATE TABLE dataset_identity (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL
);

-- What a record in another dataset became here. `distinct` rows remember a reviewed "not this
-- person" answer, one per rejected local person; every other decision is unique per foreign record.
CREATE TABLE merge_links (
    peer_dataset_id TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    foreign_id TEXT NOT NULL,
    local_id TEXT,
    decision TEXT NOT NULL CHECK (decision IN ('linked', 'created', 'distinct', 'declined')),
    rejected_local_id TEXT NOT NULL DEFAULT '',
    remote_hash TEXT,
    local_hash TEXT,
    -- 1 when `peer_dataset_id` is the database that first recorded the row, so an export names
    -- the true origin rather than whichever peer link happens to sort first.
    is_origin INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (peer_dataset_id, entity_type, foreign_id, decision, rejected_local_id)
);
CREATE UNIQUE INDEX idx_merge_links_decided
    ON merge_links (peer_dataset_id, entity_type, foreign_id) WHERE decision != 'distinct';
CREATE INDEX idx_merge_links_local ON merge_links (local_id);

-- A hard forget, named by the dataset that minted the forgotten id. Never carries content.
CREATE TABLE merge_forget_markers (
    origin_dataset_id TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    scope TEXT NOT NULL CHECK (scope IN ('person', 'record')),
    created_at TEXT NOT NULL,
    PRIMARY KEY (origin_dataset_id, entity_type, entity_id)
);

-- A local person merge, so a peer re-points its links instead of seeing a removal.
CREATE TABLE merge_redirects (
    origin_dataset_id TEXT NOT NULL,
    absorbed_id TEXT NOT NULL,
    surviving_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (origin_dataset_id, absorbed_id)
);
