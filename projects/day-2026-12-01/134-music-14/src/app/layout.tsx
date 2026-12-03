import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "크리스마스 캐럴 추천 사이트",
  description: "크리스마스 캐럴 명곡을 추천하고, 캐럴 이름으로 곡을 검색할 수 있다. 회원가입과 로그인으로 나만의 캐럴 목록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
