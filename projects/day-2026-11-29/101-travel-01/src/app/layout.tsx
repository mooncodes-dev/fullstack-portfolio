import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "춘천 닭갈비 여행 페이지",
  description: "춘천의 닭갈비 맛집과 여행 코스를 기록하고, 가게 이름으로 검색할 수 있다. 기록은 추가·수정·삭제가 가능하다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
