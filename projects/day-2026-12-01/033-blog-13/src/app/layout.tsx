import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 디퓨저 만들기 블로그",
  description: "디퓨저 만들기 과정과 향 조합을 기록하고, 향 이름으로 글을 검색할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
