import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "사하라 여행 일지 사이트",
  description: "사하라 여행 일지와 낙타 투어 정보를 공유하고, 방문자가 일지에 좋아요를 누를 수 있다. 오아시스 이름으로 일지를 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
