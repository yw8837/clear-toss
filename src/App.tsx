import { useMemo, useState } from 'react';
import { recommendTrip } from './lib/api';
import { openExternal, shareText } from './lib/platform';
import { loadProfile, loadSavedRoutes, saveProfile, saveSavedRoutes } from './lib/storage';
import { NEEDS_OPTIONS, type RecommendationResponse, type SavedRoute, type TripRequest } from './types';
import './app.css';

const initial = loadProfile();

function App() {
  const [request, setRequest] = useState<TripRequest>({ region: initial.region, needs: initial.need, origin: '' });
  const [response, setResponse] = useState<RecommendationResponse | null>(null);
  const [saved, setSaved] = useState<SavedRoute[]>(loadSavedRoutes());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const trip = response?.data;
  const isSaved = useMemo(() => !!trip && saved.some((item) => item.result.지역 === trip.지역 && item.request.needs === request.needs), [saved, trip, request.needs]);

  async function handleSearch(event: React.FormEvent) {
    event.preventDefault();
    if (!request.region.trim()) return setError('여행할 지역을 입력해 주세요.');
    setLoading(true); setError(''); setNotice(''); saveProfile({ region: request.region.trim(), need: request.needs });
    try { setResponse(await recommendTrip({ ...request, region: request.region.trim() })); }
    catch (err) { setError(err instanceof Error ? err.message : '코스를 만들지 못했어요.'); }
    finally { setLoading(false); }
  }

  function handleSave() {
    if (!trip || isSaved) return;
    const next = [{ id: crypto.randomUUID(), createdAt: new Date().toISOString(), request, result: trip }, ...saved].slice(0, 20);
    setSaved(next); saveSavedRoutes(next); setNotice('이 코스를 내 코스에 저장했어요.');
  }

  async function handleShare() {
    if (!trip) return;
    try { await shareText(`클리어루트 · ${trip.지역} 안심 코스`, `${trip.지역} ${request.needs} 여행 코스\n${trip.추천_관광지.map((place, index) => `${index + 1}. ${place.이름}`).join('\n')}`); setNotice('코스 정보를 공유했어요.'); }
    catch (err) { setNotice(err instanceof Error ? err.message : '공유할 수 없어요.'); }
  }

  return <main className="app-shell">
    <header className="hero">
      <div className="brand"><img src={`${import.meta.env.BASE_URL}clearroute-mark.png`} alt="클리어루트" onError={(e) => { e.currentTarget.style.display = 'none'; }} /><span>클리어루트</span></div>
      <p className="eyebrow">무장애 여행</p><h1>갈 수 있는 여행만,<br />클리어루트</h1>
      <p className="hero-copy">내 조건에 맞는 장소와 이동 동선을, 확인 근거와 함께 찾아드려요.</p>
    </header>

    <section className="search-card" aria-labelledby="search-title">
      <h2 id="search-title">나에게 맞는 코스 찾기</h2>
      <form onSubmit={handleSearch}>
        <label>여행할 지역<input value={request.region} onChange={(e) => setRequest({ ...request, region: e.target.value })} placeholder="예: 강릉, 해운대, 서울" maxLength={80} /></label>
        <div className="need-grid" role="group" aria-label="여행 조건">{NEEDS_OPTIONS.map((need) => <button type="button" key={need} className={request.needs === need ? 'need active' : 'need'} onClick={() => setRequest({ ...request, needs: need })}>{need}</button>)}</div>
        <label>출발지 <span className="optional">선택</span><input value={request.origin ?? ''} onChange={(e) => setRequest({ ...request, origin: e.target.value })} placeholder="예: 서울역" maxLength={120} /></label>
        <button className="primary" type="submit" disabled={loading}>{loading ? '안심 코스를 만드는 중' : '안심 코스 만들기'}</button>
      </form>
      {error && <p className="message error" role="alert">{error}</p>}{notice && <p className="message" role="status">{notice}</p>}
    </section>

    {!trip && <section className="principles"><h2>왜 안심할 수 있나요?</h2><div><article><b>조건별 확인</b><p>휠체어·영유아·임산부·고령자 조건을 나누어 봐요.</p></article><article><b>근거를 함께</b><p>확인된 편의시설과 데이터 출처를 분리해 보여드려요.</p></article><article><b>동선까지 연결</b><p>교통 거점에서 출발해 가까운 장소를 이어드려요.</p></article></div></section>}

    {trip && <section className="result" aria-live="polite">
      <div className="result-head"><div><p className="eyebrow">{request.needs} 맞춤</p><h2>{trip.지역} 안심 코스</h2><p>{trip.안내}</p></div><span className={response.meta.mode === 'live' ? 'live' : 'demo'}>{response.meta.mode === 'live' ? '실시간 데이터' : '미리보기'}</span></div>
      {trip.여행일_날씨?.하늘 && <div className="weather">여행 날씨 · {trip.여행일_날씨.하늘} {trip.여행일_날씨.최저기온}–{trip.여행일_날씨.최고기온}℃ · 강수 {trip.여행일_날씨.강수확률}%</div>}
      {trip.교통거점?.[0] && <div className="hub"><b>출발 기준</b><span>{trip.교통거점[0].이름}{trip.교통거점[0].거리_m ? ` · ${trip.교통거점[0].거리_m.toLocaleString()}m` : ''}</span></div>}
      <ol className="places">{trip.추천_관광지.map((place, index) => <li key={`${place.이름}-${index}`}><span className="order">{index + 1}</span><article><h3>{place.이름}</h3><p className="address">{place.주소}</p><div className="tags">{place.안심포인트?.slice(0, 3).map((point) => <span key={point}>{point}</span>)}</div>{place.허브_km !== undefined && <p className="small">출발지에서 {place.허브_km}km · 약 {place.허브_분}분</p>}<p className="source">{place.검증 ?? '접근성 정보 확인 필요'}</p>{place.좌표?.x && place.좌표?.y && <button className="link-button" onClick={() => openExternal(`https://map.kakao.com/link/to/${encodeURIComponent(place.이름)},${place.좌표?.y},${place.좌표?.x}`)}>지도에서 보기</button>}</article></li>)}</ol>
      {trip.장애인콜택시?.[0] && <div className="support"><b>교통약자 이동지원</b><span>{trip.장애인콜택시[0].센터} {trip.장애인콜택시[0].예약전화 ? `· ${trip.장애인콜택시[0].예약전화}` : ''}</span></div>}
      <div className="actions"><button onClick={handleSave} disabled={isSaved}>{isSaved ? '저장됨' : '내 코스에 저장'}</button><button onClick={handleShare}>코스 공유</button></div>
      <p className="disclaimer">시설 정보는 변동될 수 있어요. 방문 전 운영 여부와 필요한 편의시설을 다시 확인해 주세요.</p>
    </section>}
    {saved.length > 0 && <section className="saved"><h2>내가 저장한 코스</h2>{saved.slice(0, 3).map((item) => <button key={item.id} onClick={() => { setRequest(item.request); setResponse({ data: item.result, meta: { mode: 'demo', updatedAt: item.createdAt, source: '내 저장 코스' } }); }}>{item.result.지역} · {item.request.needs}</button>)}</section>}
  </main>;
}
export default App;