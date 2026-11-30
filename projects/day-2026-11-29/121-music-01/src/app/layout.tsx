import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "첼로 연주곡 감상 페이지",
  description: "좋아하는 첼로 연주곡과 연주자를 기록하고, 곡 제목으로 검색할 수 있다. 감상은 추가·수정·삭제가 가능하다. 방문자가 곡에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
