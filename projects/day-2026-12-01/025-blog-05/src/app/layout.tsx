import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 제로웨이스트 도전 블로그",
  description: "제로웨이스트 도전 과정과 실천 팁을 기록하고, 실천 이름으로 글을 검색할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
