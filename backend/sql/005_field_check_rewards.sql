-- 제보자 구분과 리워드 기록
--
-- 이름·연락처·계좌는 받지 않는다. reporter_key는 기기에서 만든 무작위 번호이며
-- 같은 사람의 제보를 두 사람으로 세지 않고, 리워드를 중복해 정하지 않으려고만 쓴다.
-- 002 다음에 실행한다. 다시 실행해도 안전하다.

alter table field_checks add column if not exists reporter_key text;
alter table field_checks add column if not exists reward_won integer not null default 0 check (reward_won >= 0);
alter table field_checks add column if not exists reward_paid_at timestamptz;

create index if not exists field_checks_reporter_idx
    on field_checks (reporter_key) where reporter_key is not null;
create index if not exists field_check_photos_sha_idx on field_check_photos (sha256);
