import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "골프 연습 기록 사이트",
  description: "골프 연습과 라운딩 기록을 공유하고, 골프장 이름으로 기록을 검색할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
