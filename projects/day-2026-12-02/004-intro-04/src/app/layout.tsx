import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 식물 키우기 소개 페이지",
  description: "키우는 식물들과 물주기 기록을 소개하고, 식물 이름으로 검색할 수 있다. 방문자가 식물에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
