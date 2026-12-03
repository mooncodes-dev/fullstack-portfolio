import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "우쿨렐레 연주 공유 플랫폼",
  description: "우쿨렐레 연주 영상과 코드 악보를 공유하고, 곡 이름으로 연주를 검색할 수 있다. 회원가입과 로그인으로 나만의 연주 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
