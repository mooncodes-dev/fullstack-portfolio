import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 수제 비누 만들기 소개 페이지",
  description: "직접 만든 비누와 재료를 소개하고, 비누 이름으로 검색할 수 있다. 방문자가 비누에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
