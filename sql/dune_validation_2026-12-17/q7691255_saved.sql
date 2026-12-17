-- Dune saved query 7691255: A5 D5 USDC micro: burns by initiator, redemption queue senders, PSM inflows (Mar 2023)
with burns as (
  select "from" as burner,
         sum(case when evt_block_time >= timestamp '2023-03-10 00:00' and evt_block_time < timestamp '2023-03-14 00:00' then cast(value as double)/1e6 else 0 end) as usdc_stress,
         sum(case when evt_block_time < timestamp '2023-03-07 00:00' then cast(value as double)/1e6 else 0 end) as usdc_base,
         sum(cast(value as double)/1e6) as usdc_all,
         count(*) as n
  from erc20_ethereum.evt_Transfer
  where contract_address = 0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48
    and "to" = 0x0000000000000000000000000000000000000000
    and evt_block_time >= timestamp '2023-03-03 00:00'
    and evt_block_time < timestamp '2023-03-18 00:00'
  group by 1
),
top_burners as (
  select burner from burns order by usdc_all desc limit 3
),
circle_in as (
  select "from" as sender,
         sum(case when evt_block_time >= timestamp '2023-03-10 00:00' and evt_block_time < timestamp '2023-03-14 00:00' then cast(value as double)/1e6 else 0 end) as usdc_stress,
         sum(case when evt_block_time >= timestamp '2023-03-03 00:00' and evt_block_time < timestamp '2023-03-07 00:00' then cast(value as double)/1e6 else 0 end) as usdc_base,
         sum(case when evt_block_time >= timestamp '2023-03-10 00:00' then cast(value as double)/1e6 else 0 end) as usdc_mar10_17,
         count(*) as n
  from erc20_ethereum.evt_Transfer
  where contract_address = 0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48
    and "to" in (select burner from top_burners)
    and evt_block_time >= timestamp '2023-03-03 00:00'
    and evt_block_time < timestamp '2023-03-18 00:00'
  group by 1
),
psm_in as (
  select "from" as sender,
         sum(case when evt_block_time >= timestamp '2023-03-11 00:00' and evt_block_time < timestamp '2023-03-12 00:00' then cast(value as double)/1e6 else 0 end) as usdc_mar11,
         sum(cast(value as double)/1e6) as usdc_mar10_13,
         count(*) as n
  from erc20_ethereum.evt_Transfer
  where contract_address = 0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48
    and "to" in (0x89b78cfa322f6c5de0abceecab66aee45393cc5a, 0x0a59649758aa4d66e25f08dd01271e891fe52199)
    and evt_block_time >= timestamp '2023-03-10 00:00'
    and evt_block_time < timestamp '2023-03-13 00:00'
  group by 1
),
psm_daily as (
  select date_trunc('day', evt_block_time) as d,
         sum(case when "to" in (0x89b78cfa322f6c5de0abceecab66aee45393cc5a, 0x0a59649758aa4d66e25f08dd01271e891fe52199) then cast(value as double)/1e6 else 0 end) as in_usdc,
         sum(case when "from" in (0x89b78cfa322f6c5de0abceecab66aee45393cc5a, 0x0a59649758aa4d66e25f08dd01271e891fe52199) then cast(value as double)/1e6 else 0 end) as out_usdc
  from erc20_ethereum.evt_Transfer
  where contract_address = 0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48
    and ("to" in (0x89b78cfa322f6c5de0abceecab66aee45393cc5a, 0x0a59649758aa4d66e25f08dd01271e891fe52199)
      or "from" in (0x89b78cfa322f6c5de0abceecab66aee45393cc5a, 0x0a59649758aa4d66e25f08dd01271e891fe52199))
    and evt_block_time >= timestamp '2023-03-09 00:00'
    and evt_block_time < timestamp '2023-03-14 00:00'
  group by 1
)
select * from (
  (select 'burn_by_initiator' as part, burner as addr, cast(null as timestamp) as day, usdc_stress as v1, usdc_base as v2, usdc_all as v3, n
   from burns order by usdc_all desc limit 50)
  union all
  (select 'circle_in_sender', sender, cast(null as timestamp), usdc_stress, usdc_base, usdc_mar10_17, n
   from circle_in order by usdc_mar10_17 desc limit 500)
  union all
  (select 'circle_in_total', cast(null as varbinary), cast(null as timestamp), sum(usdc_stress), sum(usdc_base), sum(usdc_mar10_17), sum(n) from circle_in)
  union all
  (select 'circle_in_distinct', cast(null as varbinary), cast(null as timestamp),
          cast(count(distinct case when usdc_stress > 0 then sender end) as double),
          cast(count(distinct case when usdc_base > 0 then sender end) as double),
          cast(count(distinct case when usdc_mar10_17 > 0 then sender end) as double),
          count(distinct sender) from circle_in)
  union all
  (select 'psm_in_sender', sender, cast(null as timestamp), usdc_mar11, usdc_mar10_13, cast(null as double), n
   from psm_in order by usdc_mar10_13 desc limit 150)
  union all
  (select 'psm_in_total', cast(null as varbinary), cast(null as timestamp), sum(usdc_mar11), sum(usdc_mar10_13), cast(null as double), sum(n) from psm_in)
  union all
  (select 'psm_in_distinct', cast(null as varbinary), cast(null as timestamp),
          cast(count(distinct case when usdc_mar11 > 0 then sender end) as double),
          cast(count(distinct case when usdc_mar10_13 > 0 then sender end) as double),
          cast(null as double), count(distinct sender) from psm_in)
  union all
  (select 'psm_daily', cast(null as varbinary), d, in_usdc, out_usdc, in_usdc - out_usdc, cast(null as bigint) from psm_daily)
)
order by part, v1 desc