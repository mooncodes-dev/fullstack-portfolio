import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "텃밭 농부의 자기소개 페이지",
  description: "텃밭 농사 경험과 기르는 작물을 소개하고, 작물 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 농사 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
