import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 커피 원두 로스팅 소개 페이지",
  description: "직접 로스팅한 원두와 추출법을 소개하고, 회원가입과 로그인으로 나만의 로스팅 기록을 관리할 수 있다. 원두 이름으로 검색할 수 있다. 원두 사진을 파일로 업로드할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
