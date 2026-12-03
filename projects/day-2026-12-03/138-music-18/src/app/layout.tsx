import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "동요 추천 플랫폼",
  description: "동요와 율동 영상을 추천하고, 동요 이름으로 곡을 검색할 수 있다. 회원가입과 로그인으로 나만의 동요 목록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
