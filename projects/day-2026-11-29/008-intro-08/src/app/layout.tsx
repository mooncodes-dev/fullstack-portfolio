import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 타로 카드 소개 페이지",
  description: "모은 타로 카드와 카드별 의미를 소개하고, 카드 이름으로 검색할 수 있다. 방문자가 카드 해석에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
