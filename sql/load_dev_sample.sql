-- load the checked-in sample into a local development database
\set ON_ERROR_STOP on

begin;

\copy bronze.historical_players from '/tmp/steam-historical-sample.csv' with (format csv, header true)

create temporary table metadata_sample (
    appid integer,
    name text,
    developer text,
    publisher text,
    score_rank text,
    positive text,
    negative text,
    userscore text,
    owners text,
    average_forever text,
    average_2weeks text,
    median_forever text,
    median_2weeks text,
    price text,
    initialprice text,
    discount text,
    ccu text
);

\copy metadata_sample from '/tmp/steam-metadata-sample.csv' with (format csv, header true)

insert into bronze.steam_metadata (appid, collected_at, payload)
select appid, now(), to_jsonb(metadata_sample)
from metadata_sample;

commit;
