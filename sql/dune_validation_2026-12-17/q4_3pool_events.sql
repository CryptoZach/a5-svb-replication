-- Q4 3pool net token flow by pool-event type of the same transaction, 2023-03-10 00:00 to 2023-03-13 01:00 UTC (token units).
with ev as (
  select tx_hash,
    bool_or(topic0 = keccak(to_utf8('TokenExchange(address,int128,uint256,int128,uint256)'))) as swap,
    bool_or(topic0 = keccak(to_utf8('AddLiquidity(address,uint256[3],uint256[3],uint256,uint256)'))) as addl,
    bool_or(topic0 = keccak(to_utf8('RemoveLiquidity(address,uint256[3],uint256[3],uint256)'))) as rml,
    bool_or(topic0 = keccak(to_utf8('RemoveLiquidityOne(address,uint256,uint256)'))) as rm1,
    bool_or(topic0 = keccak(to_utf8('RemoveLiquidityImbalance(address,uint256[3],uint256[3],uint256,uint256)'))) as rmi
  from ethereum.logs
  where contract_address = 0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1c7
    and block_time >= timestamp '2023-03-10 00:00' and block_time < timestamp '2023-03-13 01:00'
  group by 1
), tr as (
  select evt_tx_hash as tx_hash,
    case contract_address when 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48 then 'USDC' when 0xdAC17F958D2ee523a2206206994597C13D831ec7 then 'USDT' else 'DAI' end as tok,
    case when "to" = 0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1c7 then 'in' else 'out' end as dir,
    cast(value as double) / case contract_address when 0x6B175474E89094C44Da98b954EedeAC495271d0F then 1e18 else 1e6 end as v
  from erc20_ethereum.evt_Transfer
  where contract_address in (0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48, 0xdAC17F958D2ee523a2206206994597C13D831ec7, 0x6B175474E89094C44Da98b954EedeAC495271d0F)
    and ("to" = 0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1c7 or "from" = 0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1c7)
    and evt_block_time >= timestamp '2023-03-10 00:00' and evt_block_time < timestamp '2023-03-13 01:00'
)
select tr.tok, coalesce(ev.swap, false) as swap, coalesce(ev.addl, false) as add_liq, coalesce(ev.rml, false) as rm_liq,
  coalesce(ev.rm1, false) as rm_one, coalesce(ev.rmi, false) as rm_imb, ev.tx_hash is null as no_pool_event,
  sum(if(tr.dir='in', tr.v, 0)) as v_in, sum(if(tr.dir='out', tr.v, 0)) as v_out, count(*) as n_transfers, count(distinct tr.tx_hash) as n_tx
from tr left join ev on ev.tx_hash = tr.tx_hash
group by 1,2,3,4,5,6,7 order by 1,2,3,4,5,6,7
