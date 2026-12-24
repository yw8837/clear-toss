-- 웹 이용 단계별 하루 합계
--
-- 사람이나 기기를 구분하는 값은 저장하지 않는다. 날짜, 한 일, 들어온 길, 횟수만 남긴다.
-- 다시 실행해도 안전하다.

create table if not exists usage_daily (
    day date not null,
    event text not null,
    source text not null,
    total bigint not null default 0,
    primary key (day, event, source)
);

alter table usage_daily enable row level security;
