import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "여름 계곡 물놀이 날씨 기록 페이지",
  description: "여름 계곡 물놀이의 날씨와 수온을 기록하고, 회원가입과 로그인으로 나만의 기록을 관리할 수 있다. 장소 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
