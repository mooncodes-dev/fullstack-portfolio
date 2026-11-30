import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "비 오는 날 국물 요리 레시피 사이트",
  description: "비 오는 날 먹기 좋은 국물 요리를 모으고, 요리 이름으로 레시피를 검색할 수 있다. 레시피는 추가·수정·삭제가 가능하다. 방문자가 레시피에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
