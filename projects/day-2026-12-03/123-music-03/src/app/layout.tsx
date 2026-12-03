import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "붐뱁 힙합 추천 플랫폼",
  description: "붐뱁 힙합 곡과 아티스트를 추천하고, 아티스트 이름으로 곡을 검색할 수 있다. 회원가입과 로그인으로 나만의 플레이리스트를 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
