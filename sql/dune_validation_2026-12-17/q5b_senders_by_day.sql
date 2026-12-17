-- Q5b (supersedes Q5, which counted USDC mints from the zero address). Single scan of USDC transfers into the three burn wallets
-- (top 3 burners of saved query 7691255, addresses taken from Q5 output) and the two PSM addresses, Mar 1 to 17, transfers FROM the zero address excluded.
-- Periods: all = Mar 1..17, base = Mar 3..6, stress = Mar 10..13. Thresholds apply to the sender's value inside the row's own period (all-period total for daily rows).
with tr as (
  select case when "to" in (0x55fe002aeff02f77364de339a1292923a15844b8, 0x5b6122c109b78c6755486966148c1d70a50a47d7, 0x895f07957b863f4ab6086035a6990d8366bc3266) then 'circle' else 'psm' end as src,
         "from" as sender, date_trunc('day', evt_block_time) as d, cast(value as double)/1e6 as v
  from erc20_ethereum.evt_Transfer
  where contract_address = 0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48
    and "to" in (0x55fe002aeff02f77364de339a1292923a15844b8, 0x5b6122c109b78c6755486966148c1d70a50a47d7, 0x895f07957b863f4ab6086035a6990d8366bc3266, 0x89b78cfa322f6c5de0abceecab66aee45393cc5a, 0x0a59649758aa4d66e25f08dd01271e891fe52199)
    and "from" <> 0x0000000000000000000000000000000000000000
    and evt_block_time >= timestamp '2023-03-01 00:00' and evt_block_time < timestamp '2023-03-18 00:00'
), per as (
  select src, sender, d, v, p from tr cross join unnest(array['all',
     case when d >= timestamp '2023-03-03' and d < timestamp '2023-03-07' then 'base' end,
     case when d >= timestamp '2023-03-10' and d < timestamp '2023-03-14' then 'stress' end]) as u(p) where p is not null
), w as (
  select src, p, sender, d, v,
    sum(v) over (partition by src, p, sender) as tot,
    dense_rank() over (partition by src, p order by tot_all desc, sender) as rk
  from (select per.*, sum(v) over (partition by src, p, sender) as tot_all from per)
)
select src, p as period, d as day, grouping(d) as day_rolled,
  count(distinct sender) as n_senders_any, count(distinct if(v > 0, sender)) as n_senders_pos, sum(v) as value, count(*) as n_transfers,
  sum(if(rk <= 5, v)) as top5_value, sum(if(rk <= 10, v)) as top10_value,
  count(distinct if(tot >= 25177, sender)) as n_ge25177, sum(if(tot >= 25177, v)) as v_ge25177,
  count(distinct if(tot >= 100000, sender)) as n_ge100k, sum(if(tot >= 100000, v)) as v_ge100k,
  count(distinct if(tot >= 1000000, sender)) as n_ge1m, sum(if(tot >= 1000000, v)) as v_ge1m
from w group by grouping sets ((src, p, d), (src, p)) order by 1, 2, 3
