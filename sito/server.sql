-- Il server della raccolta (Supabase, progetto `ferrarese-voci`).
-- Le tabelle stanno in uno schema che l'API non espone: da fuori si passa solo
-- da public.raccogli(). È la copia di quello che c'è sul server: chi cambia
-- l'uno cambia l'altra.
create schema if not exists raccolta;
revoke all on schema raccolta from public, anon, authenticated;

create table raccolta.inviti (
  id uuid primary key default gen_random_uuid(),
  chi text not null, luogo text not null default '', varieta text not null default '',
  impronta text not null unique,          -- sha256 della chiave del link: la chiave non si conserva
  attivo boolean not null default true,
  consenso text not null default '', accordo timestamptz,
  creato timestamptz not null default now(), visto timestamptz
);
create table raccolta.risposte (
  invito uuid not null references raccolta.inviti(id) on delete cascade,
  id text not null check (id ~ '^[A-Za-z0-9_-]{1,64}$'),
  parte text not null check (parte in ('scrivi','correggi','pronuncia')),
  domanda text not null default '' check (length(domanda) <= 64),
  italiano text not null default '' check (length(italiano) <= 1000),
  proposta text not null default '' check (length(proposta) <= 1000),
  ferrarese text not null default '' check (length(ferrarese) <= 1000),
  esito text not null check (esito in ('scritta','giusta','cambiata','non_so','detta')),
  quando timestamptz not null, ricevuta timestamptz not null default now(),
  lavorata timestamptz,                   -- quando Claude l'ha portata nel traduttore
  primary key (invito, id)
);
create table raccolta.voci (
  invito uuid not null, id text not null,
  tipo text not null check (tipo ~ '^(audio|video)/' and length(tipo) <= 100),
  durata numeric not null default 0, avvisi text[] not null default '{}',
  dati bytea not null check (octet_length(dati) between 1 and 1500000),
  quando timestamptz not null,
  primary key (invito, id),
  foreign key (invito, id) references raccolta.risposte(invito, id) on delete cascade
);
alter table raccolta.inviti enable row level security;
alter table raccolta.risposte enable row level security;
alter table raccolta.voci enable row level security;

create function public.raccogli(chiave text, richiesta jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare i raccolta.inviti; r jsonb := richiesta->'riga'; v jsonb := richiesta->'voce'; azione text := richiesta->>'azione';
begin
  if chiave is null or length(chiave) < 20 then return jsonb_build_object('ok', false, 'motivo', 'link'); end if;
  select * into i from raccolta.inviti where impronta = encode(sha256(convert_to(chiave, 'UTF8')), 'hex') and attivo;
  if not found then return jsonb_build_object('ok', false, 'motivo', 'link'); end if;

  if azione = 'leggi' then
    update raccolta.inviti set visto = now() where id = i.id;
    return jsonb_build_object('ok', true, 'chi', i.chi, 'consenso', i.consenso, 'righe', coalesce((
      select jsonb_agg(jsonb_build_object('id', x.id, 'parte', x.parte, 'domanda', x.domanda, 'italiano', x.italiano,
        'proposta', x.proposta, 'ferrarese', x.ferrarese, 'esito', x.esito, 'quando', x.quando,
        'voce', exists (select 1 from raccolta.voci w where w.invito = x.invito and w.id = x.id)))
      from raccolta.risposte x where x.invito = i.id), '[]'::jsonb));
  elsif azione = 'accordo' then
    update raccolta.inviti set consenso = left(richiesta->>'testo', 40), accordo = now() where id = i.id;
    return jsonb_build_object('ok', true);
  elsif azione = 'togli' then
    delete from raccolta.risposte where invito = i.id and id = richiesta->>'id';
    return jsonb_build_object('ok', true);
  elsif azione = 'togli_tutto' then
    delete from raccolta.risposte where invito = i.id;
    update raccolta.inviti set consenso = '', accordo = null where id = i.id;
    return jsonb_build_object('ok', true);
  elsif azione = 'salva' then
    if i.consenso = '' then return jsonb_build_object('ok', false, 'motivo', 'consenso'); end if;
    if (select count(*) from raccolta.risposte where invito = i.id) >= 5000 then
      return jsonb_build_object('ok', false, 'motivo', 'pieno'); end if;
    insert into raccolta.risposte as x (invito, id, parte, domanda, italiano, proposta, ferrarese, esito, quando)
    values (i.id, r->>'id', r->>'parte', coalesce(r->>'domanda',''), coalesce(r->>'italiano',''), coalesce(r->>'proposta',''),
            coalesce(r->>'ferrarese',''), r->>'esito', (r->>'quando')::timestamptz)
    on conflict (invito, id) do update set parte = excluded.parte, domanda = excluded.domanda, italiano = excluded.italiano,
      proposta = excluded.proposta, ferrarese = excluded.ferrarese, esito = excluded.esito, quando = excluded.quando,
      ricevuta = now(), lavorata = null
      where x.quando <= excluded.quando;     -- una copia vecchia non copre quella nuova
    if v is not null and v <> 'null'::jsonb then
      insert into raccolta.voci as y (invito, id, tipo, durata, avvisi, dati, quando)
      values (i.id, r->>'id', v->>'tipo', coalesce((v->>'durata')::numeric, 0),
              array(select jsonb_array_elements_text(coalesce(v->'avvisi', '[]'::jsonb))),
              decode(v->>'base64', 'base64'), (v->>'quando')::timestamptz)
      on conflict (invito, id) do update set tipo = excluded.tipo, durata = excluded.durata, avvisi = excluded.avvisi,
        dati = excluded.dati, quando = excluded.quando where y.quando <= excluded.quando;
    elsif (r->>'senza_voce')::boolean then
      delete from raccolta.voci where invito = i.id and id = r->>'id' and quando <= (r->>'quando')::timestamptz;
    end if;
    return jsonb_build_object('ok', true);
  end if;
  return jsonb_build_object('ok', false, 'motivo', 'azione');
end $$;
revoke all on function public.raccogli(text, jsonb) from public, authenticated;
grant execute on function public.raccogli(text, jsonb) to anon;
