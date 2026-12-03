import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 소믈리에 도전 소개 페이지",
  description: "소믈리에 도전 과정과 시음한 와인을 소개하고, 와인 이름으로 검색할 수 있다. 방문자가 와인에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
