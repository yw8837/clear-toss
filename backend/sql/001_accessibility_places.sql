-- 클리어루트 무장애 장소 캐시
--
-- 공공 API가 느리거나 잠시 실패해도 앱 사용자는 즉시 결과를 받을 수 있도록
-- 접근성 상세를 Supabase에 보관한다. 장소 한 곳은 content_id로 한 번만 저장한다.
-- 외부 API 키나 사용자 개인정보는 이 테이블에 저장하지 않는다.

create table if not exists accessibility_places (
    content_id text primary key,
    content_type_id integer not null,
    category text not null,
    title text not null,
    title_normalized text not null,
    address text,
    sido text,
    sigungu text,
    longitude double precision,
    latitude double precision,
    image_url text,
    phone text,
    accessibility jsonb not null default '{}'::jsonb,
    source_name text not null default '한국관광공사 무장애 여행정보',
    source_fetched_at timestamptz not null default now(),
    last_seen_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- 이름 검색, 광역권 필터, 여행 유형 필터에 사용한다.
create index if not exists accessibility_places_title_normalized_idx
    on accessibility_places (title_normalized);
create index if not exists accessibility_places_sido_category_idx
    on accessibility_places (sido, category);
create index if not exists accessibility_places_category_idx
    on accessibility_places (category);
create index if not exists accessibility_places_coordinates_idx
    on accessibility_places (latitude, longitude)
    where latitude is not null and longitude is not null;

-- 수동 갱신의 진행 상황과 결과를 남긴다. 다음 작업자가 중단 지점을 확인할 수 있다.
create table if not exists accessibility_sync_runs (
    run_id uuid primary key,
    started_at timestamptz not null default now(),
    completed_at timestamptz,
    status text not null check (status in ('running', 'completed', 'failed')),
    requested_scope jsonb not null default '{}'::jsonb,
    listed_count integer not null default 0,
    detailed_count integer not null default 0,
    upserted_count integer not null default 0,
    skipped_count integer not null default 0,
    failed_count integer not null default 0,
    error_message text
);

comment on table accessibility_places is
'한국관광공사 무장애 여행정보를 수동 동기화한 클리어루트 읽기 전용 캐시. 앱은 이 테이블을 먼저 조회하고, 비어 있을 때만 공공 API를 보조적으로 호출한다.';

comment on table accessibility_sync_runs is
'수동 공공데이터 갱신 이력. 자동 스케줄은 사용하지 않으며, 필요할 때 scripts/sync_accessibility.py가 기록한다.';
