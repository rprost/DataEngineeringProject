create schema if not exists bronze;

create table if not exists bronze.historical_players (
    month_year text not null,
    avg_players text,
    gain text,
    percent_gain text,
    peak_players text,
    url text not null,
    activity_date text not null,
    game_name text,
    primary key (url, activity_date)
);

create table if not exists bronze.steam_metadata (
    appid integer not null check (appid > 0),
    collected_at timestamptz not null,
    payload jsonb not null check (jsonb_typeof(payload) = 'object'),
    primary key (appid, collected_at)
);
