-- 현장 검증 기록
--
-- 이용자·조사원·시설이 직접 재서 보낸 값을 검수 전까지 비공개로 보관한다.
-- 승인된 값만 추천 결과에 '직접 확인한 정보'로 붙는다.
-- 이름·연락처는 받지 않는다. 토스 계정을 연결한 사람은 앱별 userKey만 남긴다.
-- 다시 실행해도 안전하다.

create table if not exists field_checks (
    id uuid primary key,
    receipt_no text unique not null,
    status text not null default 'pending' check (status in ('pending', 'approved', 'rejected')),
    standard_version text not null,
    content_id text,
    place_name text not null,
    place_name_normalized text not null,
    address text not null,
    -- 누가 확인했는지에 따라 믿을 수 있는 정도가 달라 화면에도 구분해 보여준다.
    contributor text not null check (contributor in ('visitor', 'surveyor', 'facility')),
    checked_on date not null,
    measurements jsonb not null,
    note text not null default '',
    photo_count integer not null default 0,
    user_key bigint,
    created_at timestamptz not null default now(),
    reviewed_at timestamptz,
    reviewer_note text
);

create table if not exists field_check_photos (
    id uuid primary key,
    check_id uuid not null references field_checks(id) on delete cascade,
    mime text not null,
    bytes integer not null,
    sha256 text not null,
    body bytea not null,
    created_at timestamptz not null default now()
);

create index if not exists field_checks_content_idx
    on field_checks (content_id) where status = 'approved';
create index if not exists field_checks_name_idx
    on field_checks (place_name_normalized) where status = 'approved';
create index if not exists field_checks_pending_idx
    on field_checks (created_at) where status = 'pending';
create index if not exists field_checks_user_idx
    on field_checks (user_key) where user_key is not null;
create index if not exists field_check_photos_check_idx on field_check_photos (check_id);

-- Supabase의 공개 API 키로 검수 전 기록과 사진을 읽지 못하게 막는다.
-- 정책을 만들지 않으므로 서버(테이블 소유자) 말고는 접근할 수 없다.
alter table field_checks enable row level security;
alter table field_check_photos enable row level security;
