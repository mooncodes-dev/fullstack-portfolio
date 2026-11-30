import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "천체 사진 포럼",
  description: "천체 사진과 촬영법을 공유하고, 사진 제목으로 검색할 수 있다. 관리자가 사진을 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
