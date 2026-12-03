import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 우표 수집 소개 페이지",
  description: "우표 수집 취미와 소장품을 소개하고, 국가별로 우표를 검색할 수 있다. 방문자가 우표에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
