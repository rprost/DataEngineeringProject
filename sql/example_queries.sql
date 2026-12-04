-- PostgreSQL. Each numbered query answers the matching business question.
-- Q1: Rank games by their mean monthly average across available history.
SELECT g.appid, MAX(g.game_name) AS game_name,
       COUNT(*) AS months_observed, ROUND(AVG(f.avg_players), 2) AS avg_players
FROM gold.fact_game_activity f JOIN gold.dim_game g USING (game_key)
GROUP BY g.appid ORDER BY AVG(f.avg_players) DESC, g.appid LIMIT 10;

-- Q2: Mean activity per represented game for each primary genre and month.
SELECT d.year, d.month, ge.genre_name, COUNT(*) AS games_observed,
       ROUND(AVG(f.avg_players), 2) AS avg_players
FROM gold.fact_game_activity f JOIN gold.dim_date d USING (date_key)
JOIN gold.dim_genre ge USING (genre_key)
WHERE ge.genre_name <> 'Unknown'
GROUP BY d.year, d.month, ge.genre_name
ORDER BY d.year, d.month, AVG(f.avg_players) DESC, ge.genre_name;

-- Q3: Monthly activity and percentage change for each game.
SELECT g.appid, g.game_name, d.year, d.month, f.avg_players,
       f.peak_players, f.player_gain, f.player_change_percentage
FROM gold.fact_game_activity f JOIN gold.dim_game g USING (game_key)
JOIN gold.dim_date d USING (date_key)
ORDER BY g.appid, d.year, d.month;

-- Q4: CURRENT price versus historical mean popularity, one point per game.
-- This is descriptive association, not historical pricing or causal evidence.
WITH popularity AS (
  SELECT g.appid, AVG(f.avg_players) AS avg_players
  FROM gold.fact_game_activity f JOIN gold.dim_game g USING (game_key)
  GROUP BY g.appid
)
SELECT COUNT(*) AS games_with_price,
       ROUND(CORR(g.current_price::DOUBLE PRECISION, p.avg_players::DOUBLE PRECISION)::NUMERIC, 4)
       AS price_player_correlation
FROM popularity p JOIN gold.dim_game g USING (appid)
WHERE g.is_current AND g.current_price IS NOT NULL;

-- Q5: Mean of monthly average/peak ratios, not individual-player retention.
SELECT g.appid, MAX(g.game_name) AS game_name,
       COUNT(NULLIF(f.peak_players, 0)) AS months_observed,
       ROUND(AVG(f.avg_players / NULLIF(f.peak_players, 0)) * 100, 2) AS avg_to_peak_pct
FROM gold.fact_game_activity f JOIN gold.dim_game g USING (game_key)
GROUP BY g.appid
ORDER BY AVG(f.avg_players / NULLIF(f.peak_players, 0)) DESC NULLS LAST, g.appid;
