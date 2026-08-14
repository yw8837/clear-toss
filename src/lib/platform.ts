/** 플랫폼 기능을 한곳에 격리한다.
 * 토스 외 일반 웹뷰·브라우저로 이전하더라도 도메인 화면 코드는 수정할 필요가 없다.
 */
export async function shareText(title: string, text: string) {
  if (navigator.share) {
    await navigator.share({ title, text });
    return;
  }
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  throw new Error('이 환경에서는 공유 또는 클립보드 기능을 사용할 수 없어요.');
}

export function openExternal(url: string) {
  window.open(url, '_blank', 'noopener,noreferrer');
}