import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "탱고 음악 추천 플랫폼",
  description: "탱고 음악과 오케스트라를 추천하고, 곡 이름으로 곡을 검색할 수 있다. 회원가입과 로그인으로 나만의 탱고 목록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
