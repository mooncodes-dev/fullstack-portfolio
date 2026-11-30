import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "정원사 포트폴리오",
  description: "가꾼 정원과 식재 사례를 보여주고, 정원 이름으로 검색할 수 있다. 방문자가 정원에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
